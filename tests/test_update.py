"""The hourly update: it runs when something the forecast reads has changed and not otherwise, small moves in the odds are
not news, and a forecast once kept is never written over.

    python tests/test_update.py
"""
import contextlib, copy, io, json, os, sys, tempfile

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, HERE)
os.chdir(HERE)
import update as U                                                          # noqa: E402
U.COLLECT = lambda cache=None, aggregate=None: {'read': '2026-11-26T00:00Z', 'counts': {}, 'failed': {}, 'combined': {}, 'contracts': []}      # no test reads a market provider
U.ECONOMY = lambda: []                                                       # nor FRED
U.SPECIALS = lambda today: {'held': [], 'coming': [], 'pages': {}}         # nor Wikipedia's special elections
_FR = {'n': 3, 'leader': 'A', 'name': 'Al A', 'share': 30.0, 'second': 'B', 'second_name': 'Bo B', 'second_share': 20.0, 'lead': 10.0, 'means': [], 'last': '2026-11-20', 'polls': 3, 'stages': {}}
U.FRONTRUNNERS = lambda today: {'pages': {}, 'first': '2028-01-17', 'D': dict(_FR), 'R': dict(_FR)}      # nor its polls of the nomination races
U.ISSUES = lambda today, names=None: ([], [])                                # nor looks for new polls on the issues


def nowcast():
    return U.parse(open('data/nowcast.js').read())


def inputs():
    i = json.load(open('data/inputs.json')); i.setdefault('keys_mean', i['keys']); return i


SP = {'polls': [], 'state_questions': [], 'nominees': None}


def test_fingerprint_changes_only_with_what_the_forecast_reads():
    nc, inp = nowcast(), inputs(); base = U.fingerprint('2026-11-25', nc, inp, SP)
    same = copy.deepcopy(nc); same['generated_at'] = '2031-01-01T00:00:00Z'; same['approval']['trend'] = []
    assert U.fingerprint('2026-11-25', same, dict(inp, market_note='read again', keys_note='read again', read={'odds': 'x'}), SP) == base       # times of reading are not news
    def moved(nc2=None, inp2=None, sp2=None, day='2026-11-25'):
        new = U.fingerprint(day, nc2 or nc, inp2 or inp, sp2 or SP)
        return [k for k in new if new[k] != base[k]]
    a = copy.deepcopy(nc); a['h2h']['polls'].append(dict(a['h2h']['polls'][0], pollster='A new pollster'))
    assert moved(a) == ['national polls']
    a = copy.deepcopy(nc); a['h2h']['polls'][0]['share'] += 0.5
    assert moved(a) == ['national polls']                                                                   # a poll that was corrected
    a = copy.deepcopy(nc); a['states'][3]['demShare'] += 0.2
    assert moved(a) == ['state forecasts']
    a = copy.deepcopy(nc); a['models']['enns']['demPopular'] += 0.2
    assert moved(a) == ['state forecasts']
    assert moved(inp2=dict(inp, net_approval=inp['net_approval'] - 0.3)) == ['approval']
    # the Fifty-Two Keys count and the betting odds are shown for comparison and are not in the forecast: neither starts a run
    assert moved(inp2=dict(inp, keys=inp['keys'] + 0.02)) == [] and moved(inp2=dict(inp, keys_mean=inp['keys_mean'] + 0.005)) == [] and moved(inp2=dict(inp, market_dem=inp['market_dem'] + 0.01)) == []
    assert moved(sp2=dict(SP, polls=[{'place': 'PA', 'dem2': 51.0}])) == ['state polls']
    assert moved(sp2=dict(SP, state_questions=[{'place': 'PA', 'usable': False}])) == ['state polls']        # a poll that is listed and not used still changes the page
    assert moved(day='2026-11-26') == ['day']
    # which party people trust on the issues is news only while it counts: from the day after July 30, 2028
    trust = lambda day, dem: U.fingerprint(day, nc, dict(inp, issues={'dem': dem}), SP)
    for day in ('2026-12-28', '2028-07-30'): assert trust(day, 54.3) == trust(day, 51.0)
    a, b = trust('2028-07-31', 54.3), trust('2028-07-31', 51.0); assert [k for k in a if a[k] != b[k]] == ['polls on the issues']


def test_small_moves_in_the_odds_are_not_news():
    held = inputs(); page = lambda d, r: f'<img src="DEM.png"> {d:.1f}% <img src="REP.png"> {r:.1f}%'
    feed = {}
    real = U.get
    def fake(url, tries=3):
        if url == U.ODDS_URL: return feed['odds']
        raise OSError('not in this test')
    U.get = fake
    try:
        import polls; real_polls = polls.main; polls.main = lambda argv: 0
        d0 = round(100 * held['market_dem'], 1)
        feed['odds'] = page(d0 + 0.4, 100 - d0 - 0.4)
        _, inp, _, failed = U.read(held, held['as_of'], False, False)
        assert inp['market_dem'] == held['market_dem'] and inp['market_note'] == held['market_note']         # under a point: the price in use stays
        assert inp['odds_listed']['dem'] == float(f'{d0 + 0.4:.1f}') and inp['odds_listed']['rep'] == float(f'{100 - d0 - 0.4:.1f}')   # but the figures as listed are kept for the Research tab
        assert any('Nowcast' in f for f in failed) and not any('Keys' in f or 'odds' in f for f in failed)   # the Nowcast is needed and is reported; the Keys count is for show and is not
        assert inp['keys'] == held['keys']                                                                    # and keep their last values
        feed['odds'] = page(d0 + 2.0, 100 - d0 - 2.0)
        _, inp, _, _ = U.read(held, held['as_of'], False, False)
        assert abs(inp['market_dem'] - (d0 + 2.0) / 100) < 1e-6                                               # a point or more: taken
        feed['odds'] = page(d0 + 0.4, 100 - d0 - 0.4)
        _, inp, _, _ = U.read(held, held['as_of'], True, False)
        assert abs(inp['market_dem'] - (d0 + 0.4) / 100) < 1e-6                                               # the first run of a day takes the price as it stands
        for bad in ('<img src="DEM.png"> 140.0% <img src="REP.png"> 2.0%', 'no odds here', page(30.0, 20.0)):
            feed['odds'] = bad
            _, inp, _, failed = U.read(held, held['as_of'], True, False)
            assert inp['market_dem'] == held['market_dem'], bad                                              # a page that does not look right changes nothing
    finally:
        U.get = real; polls.main = real_polls


def forecast(p=0.62, nat=51.5, ev=284, pa=51.0):
    return {'as_of': '2026-11-25', 'days_out': 713, 'p_dem': p, 'p_model': p - 0.01, 'market': 0.67, 'p_popular': 0.73, 'national': nat, 'national_sd': 2.9, 'ev_median': ev, 'ev_lo': 214, 'ev_hi': 364,
            'tipping_point': 'PA', 'inputs': {'national_polls': 48.8, 'polls_n': 28}, 'states': [{'state': 'PA', 'mean': pa, 'p_dem': 0.58}, {'state': 'WY', 'mean': 28.0, 'p_dem': 0.0}], 'candidate': {'p_dem': 0.63, 'national': 51.4, 'ev_median': 287}}


def test_archive_keeps_each_different_forecast_once():
    with tempfile.TemporaryDirectory() as root:
        assert U.archive(forecast(), ['national polls'], root, '2026-11-25T14:37Z') == '2026-11-25T1437Z.json'
        assert U.archive(forecast(), ['day'], root, '2026-11-25T15:37Z') is None                             # the same forecast is not kept twice
        assert U.archive(forecast(p=0.6204, nat=51.52, pa=51.03), ['approval'], root, '2026-11-25T16:37Z') is None      # nor one that differs by less than can be read
        assert U.archive(forecast(p=0.6212), ['approval'], root, '2026-11-25T17:37Z')                        # a tenth of a point in the chance
        assert U.archive(forecast(p=0.6212, pa=51.2), ['state polls'], root, '2026-11-25T18:37Z')             # one state moving is enough
        assert U.archive(forecast(p=0.6212, pa=51.2, ev=285), ['approval'], root, '2026-11-25T19:37Z')
        index = json.load(open(os.path.join(root, 'index.json')))
        assert [e['file'] for e in index] == ['2026-11-25T1437Z.json', '2026-11-25T1737Z.json', '2026-11-25T1837Z.json', '2026-11-25T1937Z.json']
        first = open(os.path.join(root, index[0]['file'])).read()
        try:
            U.archive(forecast(p=0.9), ['national polls'], root, '2026-11-25T14:37Z'); raise AssertionError('a kept forecast was written over')
        except FileExistsError:
            pass
        assert open(os.path.join(root, index[0]['file'])).read() == first and len(json.load(open(os.path.join(root, 'index.json')))) == 4
        kept = json.loads(first); assert kept['states']['PA'] == [51.0, 0.58] and kept['why'] == ['national polls'] and kept['under_review']['p_dem'] == 0.63


def test_stale_inputs_are_reported():
    inp = {'read': {'nowcast': '2026-11-25', 'keys': '2026-11-24', 'odds': '2026-11-25', 'state_polls': '2026-11-22'}}
    assert U.stale(inp, '2026-11-25') == ['state polls (last read 2026-11-22)']
    got = U.stale(inp, '2026-11-26'); assert len(got) == 2 and got[0].startswith('nowcast') and not any('odds' in g or 'keys' in g for g in got)      # only what the forecast needs can go stale
    assert U.stale({}, '2026-11-26') == []


def test_feeds_are_checked_before_use():
    k = {'as_of': 'November 25, 2026', 'party_in_office': 'R', 'keys': 52, 'likely': {'in_favor': 27, 'index': 0.42}, 'mean': 0.394, 'sd': 0.132}
    assert U.keys(json.dumps(k))[:3] == (0.42, 0.132, 0.394)
    for bad in (dict(k, sd=0.9), dict(k, party_in_office='D'), dict(k, mean=1.4), dict(k, likely={'in_favor': 80, 'index': 0.42})):
        try:
            U.keys(json.dumps(bad)); raise RuntimeError('a keys feed that is not in shape was accepted')
        except AssertionError:
            pass
    try:
        U.parse('window.NOWCAST = {"states": [], "approval": {}, "h2h": {"polls": []}};'); raise RuntimeError('an empty Nowcast was accepted')
    except AssertionError:
        pass


def test_a_kept_forecast_says_what_it_was_made_from():
    """The other sites' versions go into every kept forecast, the Nowcast file itself is kept once for each version of it,
    and the files for other programs describe the forecast they hold."""
    import gzip, hashlib
    text = open('data/nowcast.js').read(); nc = U.parse(text)
    v = U.nowcast_version(text, nc)
    assert v['hash'] == hashlib.sha256(text.encode()).hexdigest()[:16] and v['as_of'] == nc['as_of'] and set(v['models']) >= {'enns', 'desart'} and v['frozen'] is bool((nc.get('desart_final') or {}).get('frozen'))
    assert U.nowcast_version(text + ' ', nc)['hash'] != v['hash']
    feed = {'as_of': 'November 25, 2026', 'date': '2026-11-25', 'party_in_office': 'R', 'keys': 52, 'engine': '2026.11b', 'format': 2, 'likely': {'in_favor': 27, 'index': 0.42}, 'mean': 0.394, 'sd': 0.132,
            'count': {'settled': 8, 'unresolved': 44, 'provisional': 0, 'held': 0, 'closed': False}, 'calls': {'D01': {'status': 'settled', 'value': False, 'final': True}},
            'index_dist': [[0.3, 0.25], [0.4, 0.5], [0.5, 0.25]]}
    kv, dist = U.keys_version(json.dumps(feed))
    assert kv['engine'] == '2026.11b' and kv['settled'] == 8 and kv['unresolved'] == 44 and dist == [[0.3, 0.25], [0.4, 0.5], [0.5, 0.25]]
    called = copy.deepcopy(feed); called['calls']['D01']['value'] = True
    assert U.keys_version(json.dumps(called))[0]['hash'] != kv['hash'], 'a call that changes is another version'
    assert U.keys_version(json.dumps(dict(feed, index_dist=[[0.3, 0.9], [1.4, 0.5]])))[1] == [], 'a spread that is not a spread is not used'
    root = tempfile.mkdtemp(); J = dict(forecast(), upstream={'tipping_point': v, 'fifty_two_keys': kv}, model={'settings': 'abc', 'sims': 40000, 'seed': 538})
    name = U.archive(J, ['a poll'], root=root, made='2027-02-01T10:00Z')
    kept = json.load(open(os.path.join(root, name)))
    assert kept['upstream']['fifty_two_keys']['hash'] == kv['hash'] and kept['model']['seed'] == 538
    path = os.path.join(root, kept['upstream']['tipping_point']['file'])
    assert gzip.decompress(open(path, 'rb').read()).decode() == text, 'the Nowcast file kept is the one the forecast was made from'
    stamp = os.path.getmtime(path)
    U.archive(dict(J, p_dem=0.7), ['the odds'], root=root, made='2027-02-01T11:00Z')
    assert os.path.getmtime(path) == stamp and len(os.listdir(os.path.join(root, 'upstream'))) == 1, 'one copy for one version, never rewritten'
    other = copy.deepcopy(J); other['upstream']['tipping_point']['hash'] = '0' * 16; other['p_dem'] = 0.4
    U.archive(other, ['x'], root=root, made='2027-02-01T12:00Z')
    assert len(os.listdir(os.path.join(root, 'upstream'))) == 1, 'a file that is not the one the forecast used is not kept under its name'
    api = tempfile.mkdtemp(); full = dict(J, as_of='2027-02-01', candidate={'p_dem': 0.9}, settings={}, states=[{'state': 'PA', 'mean': 51.0, 'lo': 45.0, 'hi': 57.0, 'p_dem': 0.6}])
    man = U.export(full, root=api); body = json.load(open(os.path.join(api, 'forecast.json')))
    assert 'candidate' not in body and body['states'][0]['state'] == 'PA' and man['upstream']['fifty_two_keys']['engine'] == '2026.11b'
    assert man['forecast']['hash'] == hashlib.sha256(open(os.path.join(api, 'forecast.json')).read().encode()).hexdigest()[:16] and not [f for f in os.listdir(api) if f.endswith('.tmp')]
    eco = man['research']['economy']; assert eco['source'].startswith('FRED') and 'not the forecast' in eco['used_by'] and set(eco) >= {'read', 'failed', 'through', 'survey'}


def test_the_economic_figures_for_research_never_touch_the_forecast():
    held = inputs(); real = U.get; calls = []
    import polls; real_polls = polls.main; polls.main = lambda argv: 0
    U.get = lambda url, tries=3: (_ for _ in ()).throw(OSError('not in this test'))
    try:
        U.ECON.clear(); U.ECONOMY = lambda: calls.append(1) or ['UNRATE']
        _, plain, _, _ = U.read(held, '2026-12-01', True, False)
        assert not calls and (plain.get('read') or {}).get('economy') == (held.get('read') or {}).get('economy'), 'FRED is read only when asked'
        _, inp, _, failed = U.read(held, '2026-12-01', True, False, economy=True)
        _, again, _, _ = U.read(held, '2026-12-01', True, False, economy=True)
        assert calls == [1] and inp['read']['economy'] == '2026-12-01' == again['read']['economy'] and inp['economy_failed'] is None, 'read once a run, and every look carries what was read'
        drop = lambda x: {k: v for k, v in x.items() if k not in ('read', 'economy_failed', 'specials_2028', 'frontrunners_2028')}      # research readings taken once a run: not read by the forecast
        assert drop(inp) == drop(plain) and not any('FRED' in f or 'econom' in f for f in failed), 'nothing the forecast reads changes, and FRED is not a source the forecast needs'
        U.ECON.clear(); U.ECONOMY = lambda: (_ for _ in ()).throw(RuntimeError('FRED did not answer'))
        with contextlib.redirect_stdout(io.StringIO()) as said:   # the outage is made up here: its warning stays out of the run's log
            _, inp, _, _ = U.read(held, '2026-12-02', True, False, economy=True)
        assert 'not read (RuntimeError: FRED did not answer)' in said.getvalue(), 'the warning is still given'
        assert 'FRED did not answer' in inp['economy_failed'] and inp['read'].get('economy') == (held.get('read') or {}).get('economy'), 'a failure is recorded, and the last good reading stands'
        assert drop(inp) == drop(U.read(held, '2026-12-02', True, False)[1])
    finally:
        U.get = real; polls.main = real_polls; U.ECON.clear(); U.ECONOMY = lambda: []


def test_a_new_fifty_two_keys_feed_brings_the_page_up_to_date_without_a_new_forecast():
    # the Fifty-Two Keys site publishes its day a few minutes after this site's first run of the day; the forecast does not
    # read it, but the page shows it, so a new version of the feed alone is news for the page (and the manifest), not for
    # the forecast
    v = lambda date, h='a': {'date': date, 'hash': h}
    held = {'upstream': {'fifty_two_keys': v('2026-11-28'), 'tipping_point': {'as_of': '2026-11-29'}}, 'lichtman_2028': {'n': 1}}
    same = copy.deepcopy(held)
    assert U.comparison_news(held, same, False) == [] and U.comparison_news(held, same, True) == ['prediction markets']
    newer = copy.deepcopy(held); newer['upstream']['fifty_two_keys'] = v('2026-11-29')
    assert U.comparison_news(held, newer, False) == ['Fifty-Two Keys'] and U.comparison_news(held, newer, True) == ['prediction markets', 'Fifty-Two Keys']
    moved = copy.deepcopy(held); moved['upstream']['fifty_two_keys'] = v('2026-11-28', 'b')
    told = copy.deepcopy(held); told['lichtman_2028'] = {'n': 2}
    assert U.comparison_news(held, moved, False) == ['Fifty-Two Keys'] and U.comparison_news(held, told, False) == ['Fifty-Two Keys']
    unread = {'upstream': {}, 'lichtman_2028': {'n': 1}}                    # the feed could not be read: the last copy stands, nothing is new
    assert U.comparison_news({'upstream': {}, 'lichtman_2028': {'n': 1}}, unread, False) == []
    # and the forecast's own fingerprint still leaves the feed out: a new feed alone never makes a new forecast
    nc = nowcast(); inp = inputs(); a = U.fingerprint('2026-11-29', nc, inp, {})
    inp2 = copy.deepcopy(inp); inp2['keys'] = 0.5; inp2['upstream'] = dict(inp2.get('upstream') or {}, fifty_two_keys=v('2026-11-30', 'c'))
    assert U.fingerprint('2026-11-29', nc, inp2, {}) == a


def test_a_source_read_again_is_saved_even_with_nothing_new():
    # the day's first run could not reach the Nowcast; a later run reads it again, with nothing in it new. Its date is saved,
    # or the monitor would see an outage that is already over. A source still out of reach keeps its old date, a run with
    # nothing read again saves nothing, and the markets' reading, timed in UTC, does not count as read again at 7 p.m.
    was = {'nowcast': '2026-12-13', 'live': '2026-12-14', 'state_polls': '2026-12-14', 'markets': '2026-12-14T05:37Z', 'economy': '2026-12-14'}
    now = dict(was, nowcast='2026-12-14', markets='2026-12-15T01:37Z')
    assert U.read_again(was, now, '2026-12-14') == ['nowcast']
    assert U.read_again(now, dict(now, markets='2026-12-15T02:37Z'), '2026-12-14') == []          # an hour later
    assert U.read_again(was, dict(was, markets='2026-12-14T09:37Z'), '2026-12-14') == []          # still out of reach
    assert U.read_again({}, {'keys': '2026-12-14'}, '2026-12-14') == ['keys'] and U.read_again(None, None, '2026-12-14') == []
    assert U.read_again({'live': '2026-12-13'}, {'live': '2026-12-14'}, '2026-12-14') == ['live']  # the live feed's own newer day


def test_lichtmans_keys_are_read_from_the_feed():
    # the six of his keys that Fifty-Two Keys scores from data, as its feed gives them; for the Research tab only
    calls = {'D01': {'status': 'settled', 'value': False, 'final': False}, 'E01': {'status': 'settled', 'value': False, 'final': True},
             'E03': {'status': 'unresolved', 'value': None, 'final': False}, 'E04': {'status': 'unresolved', 'value': None, 'final': False},
             'A09': {'status': 'unresolved', 'value': None, 'final': False}, 'B01': {'status': 'unresolved', 'value': None, 'final': False}}
    k = {'as_of': 'November 29, 2026', 'date': '2026-11-29', 'party_in_office': 'R', 'page': 'https://ka82205.github.io/fifty-two-keys/', 'calls': calls,
         'chances': {'E03': 0.776, 'E04': 0.6134, 'A09': 0.668, 'B01': 0.377, 'A01': 0.657}}
    L = U.lichtman_2028(json.dumps(k))
    assert sorted(L['keys']) == ['1', '2', '3', '4', '5', '6'] and L['keys']['1'] == {'id': 'D01', 'status': 'settled', 'value': False, 'final': False, 'chance': None}
    assert L['keys']['2']['chance'] == 0.613 and L['keys']['6']['chance'] == 0.377 and L['party_in_office'] == 'R' and L['as_of'] == 'November 29, 2026'
    # a key called on early evidence (provisional) has a value and no chance; one held back keeps its chance
    later = dict(k, calls=dict(calls, E04={'status': 'provisional', 'value': True, 'final': False}, E03={'status': 'held', 'value': None, 'final': False}), chances={'E03': 0.7, 'A09': 0.6, 'B01': 0.4})
    L2 = U.lichtman_2028(json.dumps(later)); assert L2['keys']['2'] == {'id': 'E04', 'status': 'provisional', 'value': True, 'final': False, 'chance': None} and L2['keys']['4']['chance'] == 0.7
    for bad in (dict(k, party_in_office=None), dict(k, chances={}), dict(k, calls=dict(calls, D01={'status': 'settled', 'value': None, 'final': False})),
                dict(k, chances=dict(k['chances'], B01=1.7))):
        try:
            U.lichtman_2028(json.dumps(bad)); raise RuntimeError('a keys feed that is not in shape was accepted for Lichtman\'s keys')
        except AssertionError:
            pass


def test_lichtmans_ratings_are_wikipedias():
    # his ratings as kept (data/lichtman13_wikipedia.csv, checked against Wikipedia's tables) and the record the page shows
    import csv
    R = json.load(open('data/research.json'))['lichtman']; rows = {int(r['year']): r for r in csv.DictReader(open('data/lichtman13_wikipedia.csv'))}
    for x in R['years']:
        r = rows[x['year']]; assert x['false'] == [i for i in range(1, 14) if r[f'key{i}'] == 'F'] and int(r['false_keys']) == len(x['false']) and r['incumbent_party'] == x['party'], x['year']
    assert R['n'] == 19 and R['right'] == 17 and R['missed'] == [2000, 2024] and R['open_n'] == 8 and R['true']['3'] == 11 and R['true_open']['3'] == 0
    assert [x['year'] for x in R['years'] if len(x['false']) >= 6] == [1952, 1960, 1968, 1976, 1980, 1992, 2008, 2016, 2020]


def test_lichtmans_own_ratings_are_read_from_wikipedia_and_wait_a_day():
    # his row for an election in Wikipedia's table of his predictions (a cut of the real page), then made-up rows for 2028
    import lichtman as LI
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lichtman_table.html')).read()
    r = LI.ratings(page, 2024)
    assert r['complete'] and r['false'] == 4 and [k for k, v in r['keys'].items() if v is False] == ['1', '3', '10', '12'] and r['incumbent'] == 'Kamala Harris' and r['predicted'] == 'Kamala Harris'
    assert LI.ratings(page, 2016)['false'] == 6 and LI.ratings(page, 2016)['predicted'] == 'Donald Trump' and LI.ratings(page, 2028) is None
    row = lambda cells: page.replace('</tbody></table>', '<tr><td>2028</td><td>Republican nominee<p>(Republican)</p></td><td>Democratic nominee<p>(Democratic)</p></td>' + ''.join(f'<td>{c}</td>' for c in cells) + '</tr></tbody></table>')
    keys = ['False', 'True', 'False', 'True', 'True', 'False', 'True', 'True', 'False', 'True', 'False', 'False', 'True']
    full = LI.ratings(row(keys + ['6', 'Democratic nominee', '']), 2028)
    assert full['complete'] and full['false'] == 6 and full['predicted'] == 'Democratic nominee' and full['challenger'] == 'Democratic nominee'
    part = LI.ratings(row(keys[:6] + ['Undecided'] * 7 + ['', '', '']), 2028)
    assert not part['complete'] and part['false'] is None and sum(v is not None for v in part['keys'].values()) == 6 and part['predicted'] is None
    for bad in (row(keys + ['5', 'Democratic nominee', '']), '<p>no table here</p>'):
        try:
            LI.ratings(bad, 2028); raise RuntimeError('a table that does not add up, or no table, was accepted')
        except AssertionError:
            pass
    # a reading is shown only once it has stood on two different days, and so is its taking away
    s = LI.step(None, '2028-09-05', None, 1); assert s['shown'] is None and s['read'] == '2028-09-05'
    s = LI.step(s, '2028-09-06', full, 2); assert s['shown'] is None
    s = LI.step(s, '2028-09-06', full, 3); assert s['shown'] is None                                    # the same day again: still waiting
    s = LI.step(s, '2028-09-07', part, 4); assert s['shown'] is None and s['seen']['row'] == part      # changed before it stood: waits again
    s = LI.step(s, '2028-09-08', part, 5); assert s['shown'] == part and s['revision'] == 5
    s = LI.step(s, '2028-09-09', None, 6); assert s['shown'] == part                                   # gone for a day only: still shown
    s = LI.step(s, '2028-09-10', None, 7); assert s['shown'] is None


POLLYVOTE_2024 = ('Forecast\t\t\nPresident\tHarris\tTrump\nElectoral College: Toss-up\t272.71277375\t265.28722625\nPopular vote: Toss-up\t50.487500000000004\t49.512499999999996\n'
                  'Last update: November 5, 2024, 7:15 AM EST\t\t\n' + '\t\t\n' * 20)       # pollyvote.com/data/us24/pollyvote_latest.csv, as it stands


def test_the_pollyvotes_forecast_is_read_from_its_own_table():
    # its 2024 table as the site keeps it; then the shapes that must not be taken
    r = U.pollyvote(POLLYVOTE_2024)
    assert r == {'names': ['Harris', 'Trump'], 'share': [50.49, 49.51], 'ev': [272.7, 265.3], 'updated': 'November 5, 2024, 7:15 AM EST'}, r
    assert U.pollyvote(POLLYVOTE_2024.replace('Electoral College: Toss-up\t272.71277375\t265.28722625\n', ''))['ev'] is None, 'a table with no electoral votes keeps its shares'
    for bad in (POLLYVOTE_2024.replace('50.487500000000004', '60.4875'), POLLYVOTE_2024.replace('President\tHarris\tTrump', 'President\t\t'), '<html>Not found</html>',
                POLLYVOTE_2024.replace('272.71277375', '372.7')):
        try:
            U.pollyvote(bad); raise RuntimeError('a PollyVote table that does not add up was accepted')
        except (AssertionError, ValueError):
            pass


def test_the_pollyvote_is_looked_for_once_a_day_and_never_touches_the_forecast():
    import urllib.error
    held = inputs(); real = U.get; asked = []
    import polls; real_polls = polls.main; polls.main = lambda argv: 0

    def fake(url, tries=3):
        if url == U.POLLYVOTE_URL:
            asked.append(tries)
            if not pages: raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
            return pages[0]
        raise OSError('not in this test')
    try:
        U.get = fake; U.ECONOMY = lambda: []
        pages = []; U.PV.clear(); U.LW.clear(); U.ECON.clear()
        _, plain, _, _ = U.read(held, '2027-10-01', True, False)
        assert not asked and 'pollyvote_2028' not in plain, 'looked for only on the day\'s first run'
        _, inp, _, _ = U.read(held, '2027-10-01', True, False, economy=True)
        assert asked == [1] and 'pollyvote_2028' not in inp, 'not published: one look, no retries, nothing held'
        pages = [POLLYVOTE_2024]; U.PV.clear(); U.LW.clear(); U.ECON.clear()
        _, inp, _, _ = U.read(held, '2027-10-02', True, False, economy=True)
        _, again, _, _ = U.read(held, '2027-10-02', True, False, economy=True)
        assert asked == [1, 1] and inp['pollyvote_2028']['share'] == [50.49, 49.51] and inp['pollyvote_2028']['read'] == '2027-10-02' and again['pollyvote_2028'] == inp['pollyvote_2028'], 'once a run, carried by every look'
        drop = lambda x: {k: v for k, v in x.items() if k not in ('read', 'economy_failed', 'pollyvote_2028', 'lichtman_wiki', 'specials_2028', 'frontrunners_2028')}
        assert drop(inp) == drop(U.read(held, '2027-10-02', True, False)[1]), 'nothing the forecast reads changes'
    finally:
        U.get = real; polls.main = real_polls; U.PV.clear(); U.LW.clear(); U.ECON.clear(); U.ECONOMY = lambda: []


def test_the_polls_on_the_issues_and_graefes_forecast_are_read_once_a_day():
    import urllib.error
    held = {k: v for k, v in inputs().items() if k != 'graefe_2028'}; real = U.get; asked, looked = [], []
    import polls; real_polls = polls.main; polls.main = lambda argv: 0; clear = lambda: [x.clear() for x in (U.ISS, U.GRF, U.PV, U.LW, U.ECON)]
    table = 'Forecast\t\t\nPresident\tAble\tCarter\nPopular vote: Toss-up\t50.2426\t49.7574\nLast update: June 2, 2028, 05:51 PM EST\t\t\n'

    def fake(url, tries=3):
        if url != U.GRAEFE_URL: raise OSError('not in this test')
        asked.append(tries)
        if not pages: raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
        return pages[0]
    drop = lambda x: {k: v for k, v in x.items() if k not in ('read', 'economy_failed', 'graefe_2028', 'lichtman_wiki', 'specials_2028', 'frontrunners_2028')}
    try:
        U.get = fake; pages = []; clear(); U.ISSUES = lambda today, names=None: looked.append((today, names)) or (['the poll of 2028-06-14: Democrats 47, Republicans 41'], [])
        _, plain, _, _ = U.read(held, '2028-06-15', True, False); assert not asked and not looked, 'only on the day\'s first run'
        _, inp, _, failed = U.read(held, '2028-06-15', True, False, economy=True); U.read(held, '2028-06-15', True, False, economy=True)
        assert asked == [1] and looked == [('2028-06-15', None)] and 'graefe_2028' not in inp and inp['read']['issues'] == '2028-06-15', 'one look a run'
        assert drop(inp) == drop(plain) and not any('issues' in f for f in failed), 'nothing the forecast reads changes'
        assert 'issues' in inp and U.stale({'read': {'issues': '2028-06-01'}}, '2028-06-15') == [], 'kept with the inputs; an old look is not reported before the polls count'
        assert U.stale({'read': {'issues': '2028-10-01'}}, '2028-10-09') == ['issues (last read 2028-10-01)'] and U.stale({'read': {'issues': '2028-10-03'}}, '2028-10-09') == []
        pages = [table]; clear(); U.ISSUES = lambda today, names=None: ([], ['Gallup (OSError: down)'])
        with contextlib.redirect_stdout(io.StringIO()) as said: _, inp, _, _ = U.read(held, '2028-06-16', True, False, economy=True)
        assert inp['graefe_2028']['names'] == ['Able', 'Carter'] and inp['graefe_2028']['share'] == [50.24, 49.76] and inp['graefe_2028']['updated'] == 'June 2, 2028, 05:51 PM EST' and inp['graefe_2028']['ev'] is None
        assert 'Gallup (OSError: down) was not read' in said.getvalue() and inp['read'].get('issues') == (held.get('read') or {}).get('issues'), 'a source that fails is said, and the day of the last good look stands'
        clear(); U.ISSUES = lambda today, names=None: (_ for _ in ()).throw(RuntimeError('broken'))
        with contextlib.redirect_stdout(io.StringIO()) as said: _, inp, _, _ = U.read(held, '2028-06-17', True, False, economy=True)
        assert 'were not looked for (RuntimeError: broken)' in said.getvalue() and drop(inp) == drop(U.read(held, '2028-06-17', True, False)[1])
    finally:
        U.get = real; polls.main = real_polls; clear(); U.ISSUES = lambda today, names=None: ([], [])


def test_the_pollyvote_record_is_its_own():
    # the record the Research tab shows, against its replication files as kept (data/pollyvote.csv) and this site's results
    import csv
    P = json.load(open('data/research.json'))['pollyvote']; rows = list(csv.DictReader(open('data/pollyvote.csv')))
    last = {int(r['year']): r for r in rows if r['days'] == '1'}
    by = {x['year']: x for x in P['years']}
    assert [x['year'] for x in P['years']] == [1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020, 2024] and P['n'] == 6 and (P['popular'], P['presidency']) == (5, 4)
    for y in (2004, 2008, 2012, 2024):
        assert abs(by[y]['forecast'] - float(last[y]['published'])) < 0.006, y
    assert by[2012]['forecast'] == 51.02 and P['four_part_2012'] == 50.89 and by[2016]['forecast'] == 52.5 and by[2020]['forecast'] == 47.9 and by[2024]['forecast'] == 50.49
    assert abs(P['miss'] - sum(abs(by[y]['miss']) for y in (2004, 2008, 2012, 2016, 2020, 2024)) / 6) < 0.006 and 0.7 < P['miss'] < 0.9
    assert all(sum(1 for r in rows if r['year'] == str(y)) == 100 for y in (1992, 1996, 2000, 2004, 2008, 2012, 2024)), 'the last 100 days of each election in its files'
    K = {k['kind']: k for k in P['kinds']}
    assert K['pollyvote']['days100'] < min(K[k]['days100'] for k in ('markets', 'polls', 'models', 'experts')) and K['citizens']['days100'] < K['pollyvote']['days100']


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(); print('ok', name)
