"""The update. It is run every hour and does nothing unless something the forecast reads has changed.

Each run reads four things:
    the Tipping Point Nowcast     the two academic models, national and state by state (nowcast.js): fixed for good on
                                  August 6, 2028, or earlier where an author's own forecast has replaced the site's run
    the Tipping Point live feed   the national polls, presidential approval and the nominees (live.js): written to Election Day
    Fifty-Two Keys                the count of keys and the spread of that site's run ahead (keys.json)
    electionbettingodds.com       the party odds
    PollResults.org               polls of single states (polls.py)
    issue polls                   which party people trust more on their top problem: the monthly Strength In Numbers/Verasight
                                  poll and Gallup's yearly reading (issues.py), looked for on the first run of each day.
                                  The forecast uses them over the last hundred days; the Research tab uses them all along
and, on the first run of each day and on a run started by hand, one thing the forecast never reads:
    FRED and the Philadelphia Fed consumer prices, unemployment, real GDP per capita and the population, and the Survey
                                  of Professional Forecasters, for the Research tab's primaries and economy study (misery.py).
                                  A failure keeps what is held, is a warning in the log, and is recorded in the manifest
                                  (research.economy); it never stops or changes a forecast.
    Wikipedia and the PollyVote   Lichtman's own ratings of 2028 (lichtman.py), and the PollyVote's 2028 forecast once it is
                                  published, for the Research tab's keys and combined-forecast studies. The same holds: a
                                  failure keeps what is held and never touches a forecast.
    Graefe's own forecast         Issues and Leaders for 2028, once he publishes it, for the Research tab's issues and
                                  leaders study. The same holds.

What it read is then compared with what the last forecast was made from (data/fingerprint.json). The forecast is run again
when any of these is true, and otherwise the run ends with nothing saved:
    - a poll has been added, changed or dropped, national or of a state
    - the Nowcast's forecasts or its approval average have moved
    - the day has changed: the first run of each day is always made, so the day-by-day record has every day

Every forecast that differs from the last one kept is written to docs/archive/ and never changed afterwards
(docs/archive/index.json lists them), with the versions of the other two sites it was made from and a copy of the Nowcast
file itself (docs/archive/upstream/). data/history.csv keeps one row a day, the day's latest. docs/api/ holds the current
forecast and a manifest for other programs.

A source that cannot be read keeps its last value and the run goes on. That is a warning on an ordinary run. On the day's
first run, and on a run started by hand, an input that has gone stale ends the run with an error after the forecast has
been made, so it shows up once a day and not once an hour.

    python update.py             read, compare, and run if anything is new
    python update.py --force     run even if nothing is new
    python update.py --offline   run on the copies already in data/
    python update.py --wait 240  for a run started by another site's update: look again for up to 240 seconds, since the
                                 other site's page can take a minute or two to show what it has just saved
"""
import datetime, hashlib, json, os, re, shutil, sys, time, urllib.error, urllib.request, zoneinfo

NOWCAST_URL = 'https://ka82205.github.io/tipping-point/nowcast.js'
LIVE_URL = 'https://ka82205.github.io/tipping-point/live.js'    # the polls, approval and nominees, written to Election Day (run_2028.with_live)
ODDS_URL = 'https://electionbettingodds.com/PresidentialParty2028.html'
KEYS_URLS = ('https://ka82205.github.io/misery-and-momentum/keys.json',   # Misery and Momentum's feed of the keys
             'https://ka82205.github.io/fifty-two-keys/keys.json')          # its address until the repository was renamed, December 9, 2026
ET = zoneinfo.ZoneInfo('America/New_York')
ODDS_STEP = 0.01                                    # the odds count as new once they stand this far from the price in use
STALE = {'nowcast': 1, 'state_polls': 2, 'live': 2, 'issues': 7}   # days since the last good read at which the day's first run reports it. For 'live' the
                                                    # day is the one the feed itself carries: it is written daily, so an old date means it has stopped.
                                                    # The Nowcast is read every hour whether or not it has changed: once it is fixed for good it is
                                                    # still read, and so it is never reported here for being old. The polls on the
                                                    # issues are reported only once the forecast uses them (counting below).
ARCHIVE = 'docs/archive'


def get(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (the-margin update)', 'Cache-Control': 'no-cache'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception:                            # noqa: BLE001  a second and third try before giving up
            if attempt == tries - 1: raise
            time.sleep(5 * (attempt + 1))


def get_first(urls):
    """The first of the addresses that answers, each tried as get() tries; the last one's failure if none does."""
    for i, url in enumerate(urls):
        try:
            return get(url)
        except Exception:                            # noqa: BLE001  the next address
            if i == len(urls) - 1: raise


def odds(html):
    """Democratic and Republican chances from the odds page: the first plain percentage after each party's logo.
    Changes over the last hours carry a sign and are skipped."""
    def first(after, before=None):
        a = html.index(after); b = html.index(before, a) if before else len(html)
        m = re.search(r'(?<![-+\d.])(\d{1,3}\.\d)%', html[a:b])
        return float(m.group(1))
    d, r = first('DEM.png', 'REP.png'), first('REP.png')
    assert 0 < d < 100 and 0 < r < 100 and 85 <= d + r <= 100.5, f'odds do not look right: {d}, {r}'
    return d, r


def keys(text):
    """The count from the Fifty-Two Keys feed: the share of keys in the party's favor if every open key lands the way it
    leans, the middle of that site's run ahead, and its spread."""
    k = json.loads(text); index, sd, mean = float(k['likely']['index']), float(k['sd']), float(k.get('mean', k['likely']['index']))
    assert k['party_in_office'] == 'R' and 0 < index < 1 and 0 < mean < 1 and 0.02 <= sd <= 0.3 and 0 <= int(k['likely']['in_favor']) <= int(k['keys']), 'the keys feed is not in the shape expected'
    return round(index, 3), round(sd, 3), round(mean, 3), f"Fifty-Two Keys, {k['as_of']}: {k['likely']['in_favor']} of {k['keys']} keys in the Republicans' favor if each open key lands the way it leans"


LICHTMAN = {'1': 'D01', '2': 'E04', '3': 'E01', '4': 'E03', '5': 'A09', '6': 'B01'}     # Lichtman's keys that Fifty-Two Keys scores from data
# The PollyVote's forecast of 2028, for the Research tab only, looked for where its 2024 forecast was kept
# (pollyvote.com/data/us24/pollyvote_latest.csv, the small table its home page showed). Until it is there, nothing is shown.
POLLYVOTE_URL = 'https://www.pollyvote.com/data/us28/pollyvote_latest.csv'
# Andreas Graefe's Issues and Leaders forecast of 2028, the same way: its 2024 table is pollyvote.com/data/us24/issuesandleaders_latest.csv
GRAEFE_URL = 'https://www.pollyvote.com/data/us28/issuesandleaders_latest.csv'


def pollyvote(text):
    """The PollyVote's latest forecast from that table: the two candidates as it lists them (the Democrat first, as in
    2024), their shares of the two-party vote, their electoral votes and its 'Last update' line. Nothing the forecast reads."""
    rows = [[c.strip() for c in line.split('\t')] for line in text.replace('\r', '').split('\n') if line.strip('\t ')]
    row = lambda key: next((r for r in rows if r[0].lower().startswith(key)), None)
    who, pv, ec, upd = row('president'), row('popular vote'), row('electoral college'), row('last update')
    assert who and pv and len(who) >= 3 and len(pv) >= 3 and who[1] and who[2], 'the PollyVote table is not in the shape expected'
    share = [float(pv[1]), float(pv[2])]; ev = [float(ec[1]), float(ec[2])] if ec and len(ec) >= 3 and ec[1] and ec[2] else None
    assert all(0 < s < 100 for s in share) and abs(sum(share) - 100) < 0.5 and (ev is None or (all(e >= 0 for e in ev) and 500 <= sum(ev) <= 538.5)), f'the PollyVote figures do not look right: {share}, {ev}'
    return {'names': [who[1], who[2]], 'share': [round(s, 2) for s in share], 'ev': [round(e, 1) for e in ev] if ev else None,
            'updated': upd[0].split(':', 1)[1].strip() if upd and ':' in upd[0] else None}


def lichtman_2028(text):
    """For the Research tab only: Lichtman's six keys that Fifty-Two Keys scores from published data, as its feed gives
    them, each its call (settled or not, and whether final) or its chance of holding for the party in office. The other
    seven of his keys are his own judgment and are not in the feed. Nothing the forecast reads."""
    k = json.loads(text); calls, chances = k.get('calls') or {}, k.get('chances') or {}
    out = {'as_of': k.get('as_of'), 'date': k.get('date'), 'party_in_office': k.get('party_in_office'), 'page': k.get('page'), 'keys': {}}
    for n, i in LICHTMAN.items():
        c = calls.get(i) or {}; p = chances.get(i)
        out['keys'][n] = {'id': i, 'status': c.get('status'), 'value': c.get('value'), 'final': c.get('final'), 'chance': None if p is None else round(float(p), 3)}
    called = lambda v: v['status'] in ('settled', 'provisional')            # called on an event (provisional: on early evidence), else a chance
    ok = lambda v: (called(v) and isinstance(v['value'], bool)) or (not called(v) and v['status'] in ('unresolved', 'held') and v['chance'] is not None and 0 <= v['chance'] <= 1)
    assert out['party_in_office'] in ('D', 'R') and out['as_of'] and all(ok(v) for v in out['keys'].values()), 'the keys feed is not in the shape expected for Lichtman\'s keys'
    return out


def short(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:16]


def keys_version(text):
    """Which version of the Fifty-Two Keys feed a forecast was made from, and the spread of that site's count as it gave it:
    [count to the nearest hundredth, share of runs]. The spread sums to one and lies between 0 and 1, or it is not used."""
    k = json.loads(text); c = k.get('count') or {}
    dist = [[round(float(a), 2), round(float(b), 5)] for a, b in (k.get('index_dist') or [])]
    if dist and not (abs(sum(b for _, b in dist) - 1) < 0.01 and all(0 <= a <= 1 and b >= 0 for a, b in dist)): dist = []
    calls = {i: [x.get('status'), x.get('value'), x.get('final')] for i, x in sorted((k.get('calls') or {}).items())}
    return {'date': k.get('date'), 'as_of': k.get('as_of'), 'engine': k.get('engine'), 'format': k.get('format'), 'settled': c.get('settled', k.get('settled')), 'unresolved': c.get('unresolved'),
            'provisional': c.get('provisional'), 'held': c.get('held'), 'closed': c.get('closed'),
            'approval_in': (calls.get('C01') or [None])[0] in ('provisional', 'settled'),      # the June 2028 polls are in and scored: a fact, not a date 'outlook': (k.get('outlook_from') or {}).get('date'), 'through': k.get('through'),
            'hash': short([k.get('likely'), k.get('mean'), k.get('sd'), dist, calls, k.get('engine')])}, dist


def nowcast_version(text, nc):
    """Which version of the Tipping Point Nowcast a forecast was made from. `frozen`: its long-range half is fixed on the
    polls of October 2027. `fixed`: the whole academic forecast has been posted and is not run again (from August 6, 2028);
    `redone`: the day it was redone because an author's forecast arrived after that. `sources`: for each model, the
    authors' own forecast or the site's run of it. A forecast fixed on purpose is not a failed update."""
    f = nc.get('desart_final') or {}
    ac = (nc.get('live') or {}).get('academic') or {}
    return {'as_of': nc.get('as_of'), 'generated_at': nc.get('generated_at'), 'mode': nc.get('mode'), 'frozen': bool(f.get('frozen')),
            'fixed': bool(ac.get('fixed')), 'fixed_since': ac.get('since'), 'redone': ac.get('updated'), 'sources': ac.get('sources') or nc.get('model_sources'),
            'models': {k: round(float(v['demPopular']), 3) for k, v in (nc.get('models') or {}).items() if isinstance(v, dict) and v.get('demPopular') is not None},
            'combined': round(float(nc['summary']['demPopular']), 3), 'hash': hashlib.sha256(text.encode()).hexdigest()[:16]}


def parse(text):
    d = json.loads(re.search(r'=\s*(\{[\s\S]*\});?\s*$', text).group(1))
    assert len(d['states']) >= 51 and 'approve' in d['approval'] and len(d['h2h']['polls']) > 0, 'the Nowcast file is not in the shape expected'
    return d


def counting(day):
    """Do the polls on the issues count in the forecast on this day? (model.issues_share)"""
    import model as M
    return M.issues_share((datetime.date.fromisoformat(M.ELECTION[2028]) - datetime.date.fromisoformat(str(day)[:10])).days) > 0


# ------------------------------------------------------------------------------------------- has anything changed?
def fingerprint(day, nc, inp, sp):
    """One short hash for each thing the forecast reads. Times of reading and of the other sites' own runs are left out:
    only what would move the forecast, or what the page lists, is in."""
    h = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:16]
    m = nc.get('models') or {}; f = nc.get('desart_final') or {}
    return {'day': day,
            'national polls': h(sorted([p.get('pollster'), p.get('date'), p.get('d'), p.get('r'), round(float(p['share']), 2)] for p in nc['h2h']['polls'])),
            'state forecasts': h([[(m.get(k) or {}).get('demPopular') and round(float(m[k]['demPopular']), 2) for k in ('enns', 'desart')], round(float(nc['summary']['demPopular']), 2),
                                  sorted([s['abbr'], round(float(s['demShare']), 2)] for s in nc['states']), nc.get('tickets'), bool(f.get('frozen'))]),
            'approval': h([inp['net_approval']]),
            'state polls': h([sp.get('polls'), sp.get('state_questions'), sp.get('nominees')]),
            **({'polls on the issues': h([(inp.get('issues') or {}).get('dem')])} if counting(day) else {}),
            'the method': h(dict({k: str(v) for k, v in __import__('model').SET.items()}, approval_allowance=str(inp.get('approval_drift'))))}


MARKETS = {}                                         # what this run read of the prediction markets, and whether it is news
COLLECT = None                                       # the tests put a stand-in here, so that no test asks a market provider for anything
ECON = {}                                            # this run's reading of FRED for the Research tab: read once, whatever the number of looks
ECONOMY = None                                       # the tests put a stand-in here, so that no test reads FRED
LW = {}                                              # this run's reading of Lichtman's own ratings on Wikipedia (lichtman.py): once a run
PV = {}                                              # this run's look for the PollyVote's 2028 forecast: once a run
SPD = {}                                             # this run's reading of the special elections to the House (specials.py): once a run
SPECIALS = None                                      # the tests put a stand-in here, so that no test reads Wikipedia's special elections
FRD = {}                                             # this run's reading of the 2028 nomination races' national polls (frontrunners.py): once a run
FRONTRUNNERS = None                                  # the tests put a stand-in here, so that no test reads Wikipedia's polls of the nomination races
ISS = {}                                             # this run's look for new polls on the issues (issues.py): once a run
ISSUES = None                                        # the tests put a stand-in here, so that no test looks for them
GRF = {}                                             # this run's look for Graefe's Issues and Leaders forecast of 2028: once a run


def read(inp, today, new_day, offline, economy=False):
    """Everything from the four sources. Returns (the Nowcast, the inputs as they would now stand, the state polls, the
    sources that could not be read). With economy, FRED's figures for the Research tab are read as well (once a run)."""
    import polls, run_2028
    failed = []; inp = dict(inp); seen = dict(inp.get('read') or {}); now = datetime.datetime.now(ET)
    if not offline:
        try:
            text = get(NOWCAST_URL); parse(text)
            open('data/nowcast.js', 'w').write(text); seen['nowcast'] = today
        except Exception as e:                       # noqa: BLE001  keep the copy in hand
            failed.append(f'the Nowcast ({type(e).__name__}: {e})')
        try:
            ltext = get(LIVE_URL); lv = run_2028.read_js_text(ltext)
            assert lv.get('as_of') and (lv.get('h2h') or {}).get('polls') is not None and 'approve' in (lv.get('approval') or {}), 'the live feed is not in the shape expected'
            open('data/live.js', 'w').write(ltext); seen['live'] = str(lv['as_of'])[:10]
        except Exception as e:                       # noqa: BLE001  keep the copy in hand
            failed.append(f'the live feed of polls ({type(e).__name__}: {e})')
    text = open('data/nowcast.js').read(); raw = parse(text)
    ltext = open('data/live.js').read() if os.path.exists('data/live.js') else None
    nc = run_2028.with_live(raw, run_2028.read_js_text(ltext) if ltext else None)
    up = dict(inp.get('upstream') or {}); up['tipping_point'] = nowcast_version(text, nc); inp['upstream'] = up
    if nc.get('live'): up['tipping_point_live'] = dict(nc['live'], polls=len(nc['h2h']['polls']), hash=hashlib.sha256(ltext.encode()).hexdigest()[:16])
    inp['as_of'] = today
    if not offline:
        try:
            d, r = odds(get(ODDS_URL)); price = round(d / (d + r), 4); seen['odds'] = today
            inp['odds_listed'] = {'dem': d, 'rep': r, 'at': now.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}     # as the page lists them, for the Research tab
            if new_day or abs(price - inp['market_dem']) >= ODDS_STEP:        # small hourly wobbles are not news
                inp['market_dem'] = price
                inp['market_note'] = f"electionbettingodds.com, party to win the presidency, {now.strftime('%B')} {now.day}, {now.year}: Democrats {d}%, Republicans {r}%"
        except Exception as e:                       # noqa: BLE001  keep the last price and its date
            print(f'The betting odds were not read ({type(e).__name__}); they are shown for comparison only and the forecast does not use them.')
        try:                                         # prediction markets: for comparison and for the record, never for the forecast
            import markets as MK
            cache = json.load(open('data/markets_cache.json')) if os.path.exists('data/markets_cache.json') else {}
            was = json.load(open('data/markets.json')) if os.path.exists('data/markets.json') else None
            reading = (COLLECT or MK.collect)(cache=cache, aggregate=inp.get('market_dem'))
            for name, why in reading['failed'].items(): print(f'Prediction markets: {name} was not read ({why}); the others were.')
            if reading['contracts'] or not was:
                json.dump(reading, open('data/markets.json', 'w'), indent=0); json.dump(cache, open('data/markets_cache.json', 'w'))
                MARKETS.update(reading=reading, moved=MK.moved(was, reading)); seen['markets'] = reading['read']
            print('Prediction markets:', reading['counts'], '| places with a figure:', sum(1 for k, v in reading['combined'].items() if v.get('p') is not None), '| moved' if MARKETS.get('moved') else '| no move worth a new page')
        except Exception as e:                       # noqa: BLE001  the last reading stays
            print(f'Prediction markets were not read ({type(e).__name__}: {str(e)[:100]}); they are shown for comparison only and the forecast does not use them.')
        feed = None
        try:
            feed = get_first(KEYS_URLS)
            inp['keys'], inp['keys_sd'], inp['keys_mean'], inp['keys_note'] = keys(feed); seen['keys'] = today
            up = dict(inp.get('upstream') or {}); up['fifty_two_keys'], inp['keys_dist'] = keys_version(feed); inp['upstream'] = up
        except Exception as e:                       # noqa: BLE001  keep the last count
            print(f'The Fifty-Two Keys count was not read ({type(e).__name__}); it is shown for comparison only and the forecast does not use it.')
        if feed is not None:                         # the Research tab's study of Lichtman's keys: never the forecast
            try:
                inp['lichtman_2028'] = lichtman_2028(feed)
            except Exception as e:                   # noqa: BLE001  keep the last reading
                print(f'Lichtman\'s keys were not read from the Fifty-Two Keys feed ({type(e).__name__}); the last reading is shown.')
        if economy and 'tried' not in ECON:          # research only (misery.py): nothing the forecast reads
            ECON['tried'] = True
            try:
                import misery as MI
                got = (ECONOMY or MI.refresh)(); ECON.update(read=today, failed=None)
                print('Economic figures for the Research tab (FRED):', (', '.join(got) + ' updated') if got else 'nothing new')
            except Exception as e:                   # noqa: BLE001  the figures held stay
                ECON['failed'] = f'{type(e).__name__}: {str(e)[:300]}'
                print(f'::warning::The economic figures for the Research tab were not read ({ECON["failed"]}); the last ones stay. The forecast does not use them.')
        if economy and 'tried' not in LW:            # research only (lichtman.py): his own ratings of the coming election, once a day
            LW['tried'] = True
            try:
                import lichtman as LI
                page = json.loads(get(LI.URL))['parse']; got = LI.ratings(page['text'])
                LW['record'] = LI.step(inp.get('lichtman_wiki'), today, got, page.get('revid'))
                print('Lichtman\'s ratings for ' + str(LI.YEAR) + ' on Wikipedia:', 'none yet' if got is None else f"{sum(v is not None for v in got['keys'].values())} of 13 keys rated",
                      '| shown' if LW['record']['shown'] is not None else '| none shown')
            except Exception as e:                   # noqa: BLE001  the last reading stays
                print(f'Lichtman\'s ratings were not read from Wikipedia ({type(e).__name__}: {str(e)[:120]}); the last reading stays. The forecast does not use them.')
        if 'record' in LW: inp['lichtman_wiki'] = LW['record']
        if economy and 'tried' not in PV:            # research only: the PollyVote's 2028 forecast, once a day, from when it is published
            PV['tried'] = True
            try:
                PV['reading'] = dict(pollyvote(get(POLLYVOTE_URL, tries=1)), read=today, url=POLLYVOTE_URL)
                print('The PollyVote\'s 2028 forecast:', PV['reading']['names'], PV['reading']['share'], PV['reading']['updated'])
            except urllib.error.HTTPError as e:      # not published yet: nothing new, and any reading held stays
                print(f'The PollyVote has no 2028 forecast at {POLLYVOTE_URL} yet ({e.code}).')
            except Exception as e:                   # noqa: BLE001  the last reading stays
                print(f'The PollyVote\'s 2028 forecast was not read ({type(e).__name__}: {str(e)[:120]}); the last reading stays. The forecast does not use it.')
        if 'reading' in PV: inp['pollyvote_2028'] = PV['reading']
        if economy and 'tried' not in GRF:           # research only: Graefe's own Issues and Leaders forecast of 2028, once a day, from when it is published
            GRF['tried'] = True
            try:
                GRF['reading'] = dict(pollyvote(get(GRAEFE_URL, tries=1)), read=today, url=GRAEFE_URL)
                print('Graefe\'s Issues and Leaders forecast of 2028:', GRF['reading']['names'], GRF['reading']['share'], GRF['reading']['updated'])
            except urllib.error.HTTPError as e:      # not published yet: nothing new, and any reading held stays
                print(f'There is no Issues and Leaders forecast of 2028 at {GRAEFE_URL} yet ({e.code}).')
            except Exception as e:                   # noqa: BLE001  the last reading stays
                print(f'Graefe\'s Issues and Leaders forecast of 2028 was not read ({type(e).__name__}: {str(e)[:120]}); the last reading stays. The forecast does not use it.')
        if 'reading' in GRF: inp['graefe_2028'] = GRF['reading']
        if economy and 'tried' not in ISS:           # issues.py: new polls of which party would better handle the issues, once a day; the forecast uses them over its last hundred days
            ISS['tried'] = True
            try:
                import issues as ISU
                new, missed = (ISSUES or ISU.refresh)(today, run_2028.nominees(nc))
                print('Polls on the issues:', '; '.join(new) or 'nothing new')
                for f in missed: print(f'::warning::Of the polls on the issues, {f} was not read; what is held stays, and the next day\'s run tries again. The forecast uses them only over its last hundred days.')
                if not missed: ISS['read'] = today
            except Exception as e:                   # noqa: BLE001  the polls held stay
                print(f'::warning::New polls on the issues were not looked for ({type(e).__name__}: {str(e)[:120]}); what is held stays. The forecast uses them only over its last hundred days.')
        if economy and 'tried' not in SPD:           # research only (specials.py): the specials to the House held since the last November election, once a day
            SPD['tried'] = True
            try:
                import specials as SPC
                got = (SPECIALS or SPC.live)(today); SPD['record'] = SPC.step(inp.get('specials_2028'), today, got)
                print('Special elections to the House since the last November election:', len(got['held']), 'held,', len(SPD['record']['shown']), 'shown,', len(got['coming']), 'to come')
            except Exception as e:                   # noqa: BLE001  the last reading stays
                print(f'The special elections to the House were not read from Wikipedia ({type(e).__name__}: {str(e)[:120]}); the last reading stays. The forecast does not use them.')
        if 'record' in SPD: inp['specials_2028'] = SPD['record']
        if economy and 'tried' not in FRD:           # research only (frontrunners.py): who leads the national polls of the 2028 nomination races, once a day
            FRD['tried'] = True
            try:
                import frontrunners as FRN
                got = (FRONTRUNNERS or FRN.live)(today); FRD['record'] = FRN.step(inp.get('frontrunners_2028'), today, got)
                print('The 2028 nomination races in the national polls:', '; '.join(f"{p} {got[p]['name']} {got[p]['share']}% ahead by {got[p]['lead']} ({got[p]['n']} polls)" for p in ('D', 'R')),
                      '| shown' if FRD['record']['shown'] is not None else '| none shown yet')
            except Exception as e:                   # noqa: BLE001  the last reading stays
                print(f'The polls of the 2028 nomination races were not read from Wikipedia ({type(e).__name__}: {str(e)[:120]}); the last reading stays. The forecast does not use them.')
        if 'record' in FRD: inp['frontrunners_2028'] = FRD['record']
        try:
            if polls.main([]) != 0: raise RuntimeError('no polls in hand')
            if any(v.get('answered') for k, v in (run_2028.state_poll_file().get('sources') or {}).items() if k in ('PollResults.org', "Tipping Point's saved copy")): seen['state_polls'] = today
            else: failed.append('the state polls (no source answered)')
        except Exception as e:                       # noqa: BLE001  keep the list in hand
            failed.append(f'the state polls ({type(e).__name__}: {e})')
    inp['net_approval'] = round(float(nc['approval']['approve']) - float(nc['approval']['disapprove']), 1)
    try:                                             # which party people trust on the issues, worked out again from the polls held (issues.reading)
        import issues as ISU; inp['issues'] = ISU.reading(today)
    except Exception as e:                           # noqa: BLE001  keep the last reading
        failed.append(f'the polls on the issues held ({type(e).__name__}: {str(e)[:120]})')
    if ECON.get('read'): seen['economy'] = ECON['read']
    if ISS.get('read'): seen['issues'] = ISS['read']
    if 'failed' in ECON: inp['economy_failed'] = ECON['failed']
    inp['read'] = seen
    return nc, inp, run_2028.state_poll_file(), failed


# ------------------------------------------------------------------------------------------------------ the archive
def snapshot(J, made, why):
    c = J.get('candidate') or {}
    return {'made': made, 'as_of': J['as_of'], 'days_out': J['days_out'], 'why': why,
            'p_dem': round(J['p_dem'], 4), 'p_model': round(J['p_model'], 4), 'market': round(J['market'], 4), 'p_popular': round(J['p_popular'], 4),
            'national': round(J['national'], 3), 'national_sd': round(J['national_sd'], 3), 'ev_median': int(J['ev_median']), 'ev_lo': int(J['ev_lo']), 'ev_hi': int(J['ev_hi']),
            'tipping_point': J['tipping_point'],
            'inputs': {k: (round(v, 3) if isinstance(v, float) else v) for k, v in J['inputs'].items() if k in ('national_polls', 'polls_n', 'poll_share', 'fundamentals', 'net_approval', 'keys', 'nowcast_national', 'nowcast_as_of', 'issues_share')},
            'states': {s['state']: [s['mean'], s['p_dem']] for s in J['states']},
            'without_issues': J.get('without_issues'),          # the same forecast without the issues, once they count
            'under_review': {k: (round(c[k], 4) if isinstance(c[k], float) else c[k]) for k in ('p_dem', 'national', 'ev_median') if k in c},
            # what it was made from and with: the other sites' versions, this model's settings, and the commit that ran it
            'upstream': J.get('upstream'), 'model': J.get('model'), 'commit': os.environ.get('GITHUB_SHA', '')[:12] or None}


def differs(a, b):
    """Is forecast a meaningfully different from b? A tenth of a point in the chance, a twentieth of a point in the national
    share, a different middle count of electoral votes, or the same in any one state."""
    if abs(a['p_dem'] - b['p_dem']) >= 0.001 or abs(a['national'] - b['national']) >= 0.05 or a['ev_median'] != b['ev_median']: return True
    if set(a['states']) != set(b['states']): return True
    return any(abs(a['states'][s][0] - b['states'][s][0]) >= 0.05 or abs(a['states'][s][1] - b['states'][s][1]) >= 0.005 for s in a['states'])


def archive(J, why, root=ARCHIVE, made=None):
    """Keep the forecast if it differs from the last one kept. Files are written once and never opened for writing again.
    Returns the file's name, or None if the forecast is the same as the last one kept."""
    os.makedirs(root, exist_ok=True); index = os.path.join(root, 'index.json')
    made = made or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    snap = snapshot(J, made, why)
    entries = json.load(open(index)) if os.path.exists(index) else []
    if entries:
        last = json.load(open(os.path.join(root, entries[-1]['file'])))
        if not differs(snap, last): return None
    name = made.replace(':', '') + '.json'
    keep_nowcast(snap, root)
    with open(os.path.join(root, name), 'x') as f:                    # 'x': fails rather than replace a forecast already kept
        json.dump(snap, f, separators=(',', ':'))
    entries.append({'made': made, 'as_of': snap['as_of'], 'p_dem': snap['p_dem'], 'national': snap['national'], 'ev_median': snap['ev_median'], 'why': why, 'file': name})
    json.dump(entries, open(index, 'w'), indent=0)
    return name


def keep_nowcast(snap, root=ARCHIVE, source='data/nowcast.js'):
    """Keep the Nowcast file a kept forecast was made from, once for each version of it, so that the forecast can be made
    again from what it was made from and not from what that site says today."""
    tp = (snap.get('upstream') or {}).get('tipping_point') or {}
    if not tp.get('hash') or not os.path.exists(source): return None
    raw = open(source, 'rb').read()
    if hashlib.sha256(raw).hexdigest()[:16] != tp['hash']: return None      # the file in hand is not the one the forecast used
    import gzip
    os.makedirs(os.path.join(root, 'upstream'), exist_ok=True); path = os.path.join(root, 'upstream', f"nowcast-{tp['hash']}.js.gz")
    if not os.path.exists(path):
        with open(path, 'xb') as f: f.write(gzip.compress(raw, mtime=0))
    tp['file'] = 'upstream/' + os.path.basename(path)
    lv = (snap.get('upstream') or {}).get('tipping_point_live') or {}; live = os.path.join(os.path.dirname(source), 'live.js')
    if lv.get('hash') and os.path.exists(live):        # and the live feed it read its polls from, the same way
        lraw = open(live, 'rb').read()
        if hashlib.sha256(lraw).hexdigest()[:16] == lv['hash']:
            lpath = os.path.join(root, 'upstream', f"live-{lv['hash']}.js.gz")
            if not os.path.exists(lpath):
                with open(lpath, 'xb') as f: f.write(gzip.compress(lraw, mtime=0))
            lv['file'] = 'upstream/' + os.path.basename(lpath)
    return path


def export(J, root='docs/api'):
    """The forecast as files other programs can read: api/forecast.json, and api/manifest.json saying what it is. The
    manifest is written last, so a reader that starts from it never finds a forecast half written."""
    os.makedirs(root, exist_ok=True)
    body = {k: v for k, v in J.items() if k not in ('candidate', 'settings', 'state_poll_sources')}
    text = json.dumps(body, separators=(',', ':')); tmp = os.path.join(root, 'forecast.json.tmp')
    open(tmp, 'w').write(text); os.replace(tmp, os.path.join(root, 'forecast.json'))
    try: kept = json.load(open(os.path.join(ARCHIVE, 'index.json')))
    except FileNotFoundError: kept = []
    man = {'schema': 1, 'model': 'the-margin', 'election': 2028, 'office': 'president', 'status': 'published',
           'forecast': {'as_of': J['as_of'], 'file': 'api/forecast.json', 'hash': hashlib.sha256(text.encode()).hexdigest()[:16], 'last_kept': kept[-1]['file'] if kept else None, 'kept': len(kept)},
           'units': {'shares': "Democratic share of the two-party vote, in percent (0 to 100)", 'margins': 'twice the share less 100: positive is Democratic', 'chances': 'between 0 and 1',
                     'ranges': 'the 10th and 90th of every hundred simulated results'},
           'model_version': J.get('model'), 'upstream': J.get('upstream'), 'archive': 'archive/index.json', 'history': 'https://github.com/KA82205/the-margin/blob/main/data/history.csv',
           'made': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'commit': os.environ.get('GITHUB_SHA', '')[:12] or None,
           'markets_read': (J.get('markets') or {}).get('read'), 'markets': {'counts': (J.get('markets') or {}).get('counts'), 'failed': (J.get('markets') or {}).get('failed')},
           'sources': {'state polls': 'PollResults.org and VoteHub, CC BY 4.0; not affiliated with this site'},
           'research': research()}
    tmp = os.path.join(root, 'manifest.json.tmp'); json.dump(man, open(tmp, 'w'), indent=1); os.replace(tmp, os.path.join(root, 'manifest.json'))
    return man


def research():
    """The figures behind the Research tab's primaries and economy study, for the manifest: when FRED was last read, what failed
    the last time it was tried (None when it worked), and the months and quarter the figures reach. The forecast does
    not use them."""
    try: held = json.load(open('data/inputs.json'))
    except (OSError, ValueError): held = {}
    try: ms = json.load(open('data/misery.json')); through, survey = ms.get('through'), (ms.get('next') or {}).get('survey')
    except (OSError, ValueError): through = survey = None
    return {'economy': {'source': 'FRED and the Survey of Professional Forecasters', 'read': (held.get('read') or {}).get('economy'), 'failed': held.get('economy_failed'), 'through': through, 'survey': survey,
                        'used_by': 'the Research tab only (misery.py); not the forecast'}}


# --------------------------------------------------------------------------------------------------------- the run
def stale(inp, today):
    """Inputs that have gone without a good read for too long."""
    day = datetime.date.fromisoformat; out = []
    for k, limit in STALE.items():
        last = (inp.get('read') or {}).get(k)
        if k == 'issues' and not counting(today): continue
        if last and (day(today) - day(last)).days >= limit:
            out.append(f'the live feed of national polls (last written {last})' if k == 'live' else f'{k.replace("_", " ")} (last read {last})')
    return out


def say(key, value):
    """A result for the workflow that started the run."""
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f: f.write(f'{key}={value}\n')


def comparison_news(held, inp, markets_moved):
    """What is new among the things shown beside the forecast but not read by it: the prediction markets, and the
    Fifty-Two Keys feed (which version of it the page shows, the alternatives on the Model tab built from its count, and
    Lichtman's keys as it reports them). Either brings the page and its manifest up to date without a new forecast. The
    Fifty-Two Keys site publishes its day's update a few minutes after this site's first run of the day, so without this
    the page went on naming the day before's feed until something else moved the forecast."""
    news = ['prediction markets'] if markets_moved else []
    was, now = (held.get('upstream') or {}).get('fifty_two_keys'), (inp.get('upstream') or {}).get('fifty_two_keys')
    if now and (now != was or inp.get('lichtman_2028') != held.get('lichtman_2028')): news.append('Fifty-Two Keys')
    return news


def read_again(was, now, today):
    """The sources dated today that the inputs in hand date earlier: read again on a later run of the day, after the day's
    first run could not reach them. They are saved even when nothing in them is new, so that the day of the last good
    reading (inputs.json's "read", which the monitor checks) never looks older than it is. The markets' reading carries
    its time in UTC, which turns to the next day at 7 p.m. in the East: a source already read today is never counted."""
    was = was or {}
    return sorted(k for k, v in (now or {}).items() if str(was.get(k) or '')[:10] < today <= str(v or '')[:10])


def checked_run():
    """run_2028.py, then its numbers checked (output_checks.py) before anything is kept or published. A forecast that
    fails is put back to the last one, and the run stops, marked as failed at once."""
    import run_2028, output_checks as OC
    path = 'data/forecast_2028.json'; last = open(path).read() if os.path.exists(path) else None
    run_2028.main()
    try:
        OC.presidential(json.load(open(path)))
    except RuntimeError:
        if last is not None: open(path, 'w').write(last)
        say('alert', 'true'); raise


def main(argv):
    offline, force = '--offline' in argv, '--force' in argv
    wait = int(argv[argv.index('--wait') + 1]) if '--wait' in argv else 0
    today = datetime.datetime.now(ET).date().isoformat()
    held = json.load(open('data/inputs.json')); new_day = held['as_of'] < today
    if new_day:                                      # keep yesterday's inputs, to show what moved
        shutil.copy('data/inputs.json', 'data/prev_inputs.json'); shutil.copy('data/nowcast.js', 'data/prev_nowcast.js')
        if os.path.exists('data/live.js'): shutil.copy('data/live.js', 'data/prev_live.js')
        if os.path.exists('data/live.js'): shutil.copy('data/live.js', 'data/prev_live.js')
        if os.path.exists('data/state_polls.json'): shutil.copy('data/state_polls.json', 'data/prev_state_polls.json')
    old = json.load(open('data/fingerprint.json')) if os.path.exists('data/fingerprint.json') else {}
    started = time.time()
    while True:
        nc, inp, sp, failed = read(held, today, new_day, offline, economy=new_day or force)
        fp = fingerprint(today, nc, inp, sp); what = [k for k in fp if fp[k] != old.get(k)]
        if what or force or time.time() - started >= wait: break
        time.sleep(45)
    for f in failed: print(f'::warning::Could not read {f}; the last copy is used.')
    if not what and not force:
        news = comparison_news(held, inp, MARKETS.get('moved'))
        back = [] if offline else read_again(held.get('read'), inp.get('read'), today)
        if not news and not back:
            print(f'Nothing new since the forecast of {held["as_of"]}: no run.'); say('changed', 'false')
            return 0
        # Only what is shown beside the forecast moved: the markets, or the Fifty-Two Keys feed. The official forecast is not
        # made again: the inputs it reads are the same, so it gives the same simulated elections, and its figures, its archive
        # and its record stand. The comparison beside it, the record of prices and the manifest are brought up to date.
        # A source read again after a run that could not reach it, with nothing in it new, is saved the same way: the date of
        # its last good reading, which the monitor checks, is then never older than it really is.
        import markets as MK, make_page
        if news: print('New: ' + ' and '.join(news) + ' only. The official forecast is unchanged; what is shown beside it is updated.')
        if back: print('Read again after a run that could not reach them, with nothing in them new: ' + ', '.join(back) + '. Their dates are saved; the official forecast is unchanged.')
        json.dump(inp, open('data/inputs.json', 'w'), indent=1); checked_run()
        if MARKETS.get('reading'): print('Price lines added:', MK.keep(MARKETS['reading']))
        make_page.main(); export(json.load(open('data/forecast_2028.json')))
        say('changed', 'true'); say('what', '; '.join(([' and '.join(news) + ' (comparison only)'] if news else []) + (['read again: ' + ', '.join(back)] if back else [])))
        return 0
    print('New:', ', '.join(what) if what else 'nothing (forced)')
    json.dump(inp, open('data/inputs.json', 'w'), indent=1)
    import make_page
    checked_run()
    if MARKETS.get('reading'):
        import markets as MK; print('Price lines added:', MK.keep(MARKETS['reading']))
    if not offline:                                  # a run on the copies in hand is not a new published forecast
        kept = archive(json.load(open('data/forecast_2028.json')), [w for w in what if w != 'day'] or (['a new day'] if 'day' in what else ['a run asked for by hand']))
        print('Kept as', kept) if kept else print('The forecast is the same as the last one kept: nothing added to the archive.')
    make_page.main()
    export(json.load(open('data/forecast_2028.json')))
    json.dump(fp, open('data/fingerprint.json', 'w'), indent=1)
    say('changed', 'true'); say('what', ', '.join(w for w in what if w != 'day') or ('a new day' if 'day' in what else 'a run asked for by hand'))
    old_news = stale(inp, today) if (new_day or force or not os.environ.get('GITHUB_ACTIONS')) else []
    for s in old_news: print(f'::error::Stale input: {s}.')
    if old_news: say('alert', 'true')
    return 1 if old_news else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
