"""What the three sites publish: every file read as the public reads it, checked for shape and sense, and dated.

The last time a source was read is kept apart from the date of the newest figure it holds: an economic series published
monthly is up to date with a figure two months old, and a feed read this hour can still hold nothing newer than last week.
"""
import datetime as dt, os, json, math, re, sys
from .base import OWNER, SITES, Finding, day, gh_repo, hours, iso, months_between, raw, repo_url, say_age, say_day, site_file, when
from .runs import js_object
from .web import Failed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the repository: output_checks.py, lichtman.py

MARGIN = 'the-margin'; TP = 'tipping-point'; FTK = 'fifty-two-keys'
HEALTH = {   # job: (component, how often it runs)
    'senate-forecast': ('Senate forecast', 'hourly'), 'house-forecast': ('House forecast', 'hourly'), 'governor-forecast': ('Governor forecast', 'hourly'),
    'senate-money': ('Senate campaign money', 'daily'), 'senate-after': ('Senate after the election', 'weekly'),
    'house-after': ('House after the election', 'weekly'), 'governor-after': ('Governors after the election', 'weekly'),
}
JOB_WF = {'senate-forecast': 'senate.yml', 'house-forecast': 'house.yml', 'governor-forecast': 'governor.yml', 'senate-money': 'senate-money.yml',
          'senate-after': 'senate-after.yml', 'house-after': 'house-after.yml', 'governor-after': 'governor-after.yml'}
KEY_IDS = [f'{g}{i:02d}' for g, n in (('A', 18), ('B', 15), ('C', 6), ('D', 6), ('E', 7)) for i in range(1, n + 1)]
STATUSES = ('settled', 'provisional', 'unresolved', 'held')
FROZEN_METHOD = {'sims': 40000, 'seed': 538, 'approval_drift': 15.0}      # The Margin's frozen method (RUNBOOK.md, The method is frozen)
CIVIQS_WATCH, CIVIQS_ACTION = 28, 35


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def chance(x):
    return num(x) and -1e-9 <= x <= 1 + 1e-9


def _get(ctx, url, what, repo, component, js=False, key=None):
    """A file read and parsed, or None with an ACTION finding saying it is missing or malformed."""
    try:
        t = ctx.web.text(url)
        return js_object(t) if js else json.loads(t)
    except (Failed, ValueError) as e:
        status = getattr(e, 'status', None)
        ctx.add(Finding(key or f'{repo}/file/{what}', 'ACTION', repo, component, f'{what} could not be read' + (f' ({status})' if status else ' (not valid JSON)'),
                        detail=str(e)[:300], link=url, notify_after=60, cause='The file is missing, cut short or malformed, or GitHub did not answer.',
                        working='Readers keep the last copy they had; the sites keep their last good figures.',
                        fix='Usually passes. If it lasts: the run that writes it says why in its log; running that workflow by hand writes it again.'))
        return None


# ===================================================================================================== The Margin
def margin(ctx):
    man = ctx.data.get('served', {}).get(MARGIN) or _get(ctx, site_file(MARGIN, 'api/manifest.json'), 'api/manifest.json', MARGIN, 'Presidential forecast')
    F = _get(ctx, site_file(MARGIN, 'api/forecast.json'), 'api/forecast.json', MARGIN, 'Presidential forecast')
    inp = _get(ctx, raw(MARGIN, 'data/inputs.json'), 'data/inputs.json', MARGIN, 'Presidential forecast')
    sys.path.insert(0, ROOT)
    try:
        import output_checks as OC
    except ImportError:
        OC = None
    link = repo_url(MARGIN, '/actions/workflows/update.yml')
    if man and F:
        ctx.data['margin'] = {'manifest': man, 'forecast': F, 'inputs': inp}
        as_of = (man.get('forecast') or {}).get('as_of') or F.get('as_of')
        old = ctx.days_old(as_of)
        ctx.comp(MARGIN, 'Presidential forecast', last_forecast=man.get('made'), as_of=as_of, link=link, next_note='each hourly check that finds something new, and the first of each day',
                 value=f"Democrats {100 * F['p_dem']:.1f}%" if chance(F.get('p_dem')) else None)
        if old is None or old > 1:
            ctx.add(Finding(f'{MARGIN}/forecast-date', 'ACTION', MARGIN, 'Presidential forecast', f'The forecast is dated {say_day(as_of)}, older than yesterday',
                            since=as_of, link=link, cause='The first check of each day always makes a forecast; none has gone through since.',
                            working='The page shows the last forecast, with its date.', fix='See the hourly check\'s runs: the latest failure says why.',
                            you='Only if the hourly check is not failing too (then it is the place to look).'))
        if OC:
            try:
                OC.presidential(F)
            except RuntimeError as e:
                ctx.add(Finding(f'{MARGIN}/forecast-invalid', 'ACTION', MARGIN, 'Presidential forecast', 'The published forecast fails its own checks', detail=str(e)[:600],
                                link=site_file(MARGIN, 'api/forecast.json'), cause='The forecast\'s numbers do not add up (a chance outside 0 to 1, electoral votes not 538, an interval out of order).',
                                fix='This should have been stopped before publishing (output_checks.py); the run that made it needs a look.', you='Yes: ask for a look in a chat.'))
        _large_move(ctx, F)
        _method(ctx, man, inp)
        _margin_upstream(ctx, man, inp)
        mk = man.get('markets') or {}; failed = mk.get('failed') or {}; counts = mk.get('counts') or {}
        if failed:
            fine = [p for p in counts if p not in failed and counts.get(p)]
            for p, why in failed.items():
                ctx.add(Finding(f'{MARGIN}/markets/{p}', 'WATCH', MARGIN, 'Prediction markets (comparison only)', f'{p} was not read ({str(why)[:120]})',
                                link=site_file(MARGIN, 'api/manifest.json'), notify_after=24 * 60,
                                working=('The others were read: ' + ', '.join(fine) + '. ' if fine else '') + 'Markets are shown for comparison only and the forecast does not use them.',
                                cause='The provider did not answer or changed its listing.', fix='Usually passes. If it lasts for days, the reader in markets.py may need to learn a new layout.'))
    if inp: _margin_reads(ctx, inp, man)
    for name, path in (('Senate', 'api/senate.json'), ('House', 'api/house.json'), ('Governor', 'api/governor.json')):
        d = _get(ctx, site_file(MARGIN, path), path, MARGIN, f'{name} forecast')
        if not d: continue
        ctx.data.setdefault('margin', {})[name.lower()] = d
        if OC:
            try:
                chk = dict(d, caucus_distribution=list((d.get('distribution') or {}).values())) if name == 'Senate' else d
                {'Senate': OC.senate, 'House': OC.house, 'Governor': OC.governor}[name](chk)
            except RuntimeError as e:
                ctx.add(Finding(f'{MARGIN}/{name.lower()}-invalid', 'ACTION', MARGIN, f'{name} forecast', f'The published {name} forecast fails its own checks', detail=str(e)[:600],
                                link=site_file(MARGIN, path), cause='Its numbers do not add up, or races are missing.', you='Yes: ask for a look in a chat.'))
        ctx.data.setdefault('margin_dates', {})[name] = d.get('as_of')
    for job, (component, often) in HEALTH.items():
        _health(ctx, job, component, often)
    idx = _get(ctx, site_file(MARGIN, 'archive/index.json'), 'archive/index.json', MARGIN, 'Archive')
    if idx is not None and man:
        lst = idx if isinstance(idx, list) else idx.get('forecasts') or []
        kept = (man.get('forecast') or {}).get('kept'); last = (man.get('forecast') or {}).get('last_kept')
        ctx.comp(MARGIN, 'Archive of forecasts', last_forecast=lst[-1]['made'] if lst else None, count=len(lst), link=repo_url(MARGIN, '/tree/main/docs/archive'))
        if kept is not None and (kept != len(lst) or (lst and last != lst[-1]['file'])):
            ctx.add(Finding(f'{MARGIN}/archive-mismatch', 'WATCH', MARGIN, 'Archive of forecasts', f'The manifest counts {kept} kept forecasts and the archive lists {len(lst)}',
                            link=site_file(MARGIN, 'archive/index.json'), notify_after=180, cause='A deployment caught half way, or a forecast written without its index.'))


def _health(ctx, job, component, often):
    url = site_file(MARGIN, f'api/health/{job}.json'); H = _get(ctx, url, f'health/{job}.json', MARGIN, component)
    if not H: return
    run = (ctx.data.get('jobs') or {}).get(JOB_WF[job]) or {}
    ctx.comp(MARGIN, component, last_check=run.get('last') or H.get('last_run'), last_retrieval=H.get('last_success'), health_file=url, link=H.get('workflow'),
             next_note={'hourly': 'after each hourly presidential check', 'daily': 'once a day', 'weekly': 'once a week (Mondays, or when due)'}[often],
             ok=H.get('ok'), overdue_after=H.get('overdue_after'))
    err = H.get('error') or ''
    if H.get('ok') is False:
        fs = H.get('failing_since'); old = ctx.days_old(fs) or 0
        since = fs if old >= 1 else None
        base = dict(site=MARGIN, component=component, link=H.get('workflow'), detail=err[:600], working='The tab keeps its last good figures.')
        if job.endswith('-after') and 'not added yet' in err:
            sev = 'ACTION' if old >= 42 else 'WATCH'
            ctx.add(Finding(f'{MARGIN}/{job}', sev, summary=f'The last election\'s results are not all in yet ({err[:140]})', since=fs, notify_after=21 * 24 * 60 if sev == 'WATCH' else 0,
                            cause='Seven weeks after an election some results are still missing where the job reads them (usually Wikipedia, which fills in over weeks).',
                            fix='Usually nothing: each week\'s run tries again. After six weeks the reader may need a hand (the message lists what is missing).',
                            you='Nothing for now.' if sev == 'WATCH' else 'Yes: ask for a look in a chat; the message lists what is missing.', **base))
        elif job == 'senate-money':
            key_problem = re.search(r'FEC_API_KEY is not set|refused|403|401|key', err, re.I)
            sev = 'ACTION' if (old >= 2 or re.search(r'not set', err)) else 'WATCH'
            ctx.add(Finding(f'{MARGIN}/{job}', sev, summary=f'The FEC totals were not read: {err[:140]}', since=since,
                            cause='The FEC key is missing or was refused' if key_problem else 'The FEC\'s service did not answer.',
                            fix='Save a new key from api.data.gov as FEC_API_KEY (Settings, Secrets and variables, Actions).' if key_problem else 'Usually passes the next day.',
                            you='Yes: replace the FEC_API_KEY secret.' if key_problem and sev == 'ACTION' else 'Nothing for now.',
                            working='The Senate tab keeps the last totals; the forecast does not use them.', **{k: v for k, v in base.items() if k != 'working'}))
        else:
            ctx.add(Finding(f'{MARGIN}/{job}', 'ACTION', summary=f'{component} failed: {err[:160]}', since=since, notify_after=0 if old >= 1 else (24 * 60 if often == 'weekly' else 120),
                            cause='A page it reads changed shape or did not answer, or the numbers failed their checks (the error says which).',
                            fix='RUNBOOK.md lists each error and what to do; most pass by themselves.', you='Only if it lasts a day or more.',
                            recovery='The next run tries again by itself.', **base))
    # Overdue means the job has stopped running (health.py: "ok true but today later than overdue_after"). A job that runs
    # on time and reports a failure is covered above, with its place in the calendar (the after-election jobs say "not
    # added yet" for weeks after an election, which is expected).
    od = H.get('overdue_after'); ran = ctx.days_old(H.get('last_run'))
    still_running = H.get('ok') is False and ran is not None and ran <= {'hourly': 1, 'daily': 2, 'weekly': 8}[often]
    if od and ctx.today > day(od) and not still_running:
        ctx.add(Finding(f'{MARGIN}/{job}/overdue', 'ACTION', MARGIN, component, f'No good run since {say_day(H.get("last_success"))}; it was due by {say_day(od)}',
                        since=od, link=H.get('workflow'), cause='The job has stopped being started, or every run since has failed before saving.',
                        working='The tab keeps its last good figures.', fix='Run the workflow by hand from the Actions tab; the monitor starts it itself.',
                        you='Only if the monitor\'s own start does not clear it.'))


def _large_move(ctx, F):
    """A large move is not an error. It is looked into: did an input the forecast reads change? (The archive says, for
    each forecast kept, what was new.)"""
    p = F.get('p_dem'); was = ctx.seen('margin_p')
    hist = [x for x in (ctx.seen('margin_p_hist') or []) if ctx.age_h(x[0]) is not None and ctx.age_h(x[0]) < 48] + [[iso(ctx.now), p]]
    ctx.remember('margin_p_hist', hist[-60:]); ctx.remember('margin_p', p)
    day_ago = [v for t, v in hist if 20 <= (ctx.age_h(t) or 0) <= 28] or [hist[0][1]]
    move = abs(p - day_ago[0]) if chance(p) and chance(day_ago[0]) else 0
    if move >= 0.10:
        try:
            idx = ctx.web.json(site_file(MARGIN, 'archive/index.json'))
            why = [w for e in (idx if isinstance(idx, list) else idx.get('forecasts', []))[-20:] if (ctx.age_h(e.get('made')) or 99) < 30 for w in e.get('why') or []]
        except Failed:
            why = []
        real = [w for w in why if w not in ('a new day', 'a run asked for by hand', 'Fifty-Two Keys', 'prediction markets')]
        ctx.remember('margin_move', {'move': round(move, 3), 'why': sorted(set(why)), 'at': iso(ctx.now)})
        if not real:
            ctx.add(Finding(f'{MARGIN}/large-move', 'WATCH', MARGIN, 'Presidential forecast', f'The Democratic chance moved {100 * move:.0f} points in a day with no change of input recorded',
                            detail='Forecasts kept in the last day were made for: ' + (', '.join(sorted(set(why))) or 'nothing recorded'), link=site_file(MARGIN, 'archive/index.json'),
                            cause='Large moves come from new polls, a new Nowcast or the calendar; none is recorded, so this needs a look.',
                            working='Nothing is broken by this alone.', fix='Compare the last two archived forecasts (docs/archive) and their inputs.', you='A look, when convenient.'))


def _method(ctx, man, inp):
    """The method is frozen (RUNBOOK.md): the simulation count, the seed, the approval allowance and the model's settings
    only change with a line in data/methods.json."""
    mv = man.get('model_version') or {}
    bad = []
    if mv.get('sims') != FROZEN_METHOD['sims']: bad.append(f"{mv.get('sims')} simulated elections, not {FROZEN_METHOD['sims']}")
    if mv.get('seed') != FROZEN_METHOD['seed']: bad.append(f"seed {mv.get('seed')}, not {FROZEN_METHOD['seed']}")
    if inp and float(inp.get('approval_drift', -1)) != FROZEN_METHOD['approval_drift']: bad.append(f"approval allowance {inp.get('approval_drift')}, not 15")
    if bad:
        ctx.add(Finding(f'{MARGIN}/method-frozen', 'ACTION', MARGIN, 'Method', 'The frozen method has changed: ' + '; '.join(bad), link=repo_url(MARGIN, '/blob/main/data/methods.json'),
                        cause='A change to the code or to data/inputs.json; the method is frozen until the election except to fix a fault.',
                        fix='If it was not meant, revert the commit that changed it; if it was, record it in data/methods.json.', you='Yes: confirm it was meant.'))
    s = mv.get('settings'); was = ctx.seen('margin_settings')
    if s and was and s != was:
        ctx.remember('margin_settings_changed', iso(ctx.now))
    if s: ctx.remember('margin_settings', s)
    ch = ctx.seen('margin_settings_changed')
    age = ctx.age_h(ch) if ch else None
    if age is not None and age < 72:          # from the run that sees the change (an age of 0 counts)
        ctx.add(Finding(f'{MARGIN}/method-settings', 'WATCH', MARGIN, 'Method', f'The model\'s settings changed ({say_age(ctx.age_h(ch))} ago)', since=ch,
                        link=repo_url(MARGIN, '/blob/main/data/methods.json'), cause='A change to model.py\'s settings; allowed only to fix a fault, with a line in data/methods.json.',
                        fix='Check that data/methods.json has a line for it.', you='A look: was it meant?'))


def _margin_upstream(ctx, man, inp):
    """Is The Margin's forecast made from Tipping Point's Nowcast as it stands? (A new Nowcast whose numbers did not move
    makes no new forecast, so the numbers are compared, not the times.)"""
    tp = ((man.get('upstream') or {}).get('tipping_point') or {}); nc = ctx.data.get('nowcast')
    if not nc or not tp: return
    theirs = nc.get('summary', {}).get('demPopular'); ours = tp.get('combined')
    gen = nc.get('generated_at'); h = ctx.age_h(gen)
    if num(theirs) and num(ours) and abs(theirs - ours) > 0.01 and h is not None and h > 2:
        ctx.add(Finding(f'{MARGIN}/tp-behind', 'ACTION', MARGIN, 'Tipping Point upstream', f"The forecast uses Tipping Point's national figure {ours:.2f}; Tipping Point has published {theirs:.2f} ({say_age(h)} ago)",
                        since=gen, link=repo_url(MARGIN, '/actions/workflows/update.yml'), notify_after=60,
                        cause='The Margin did not read the new Nowcast, or read it and did not run (its runs say which).',
                        working='The Margin keeps its last forecast; Tipping Point is up to date.', fix='Run The Margin\'s Forecast workflow by hand; if it fails, its log says why.'))


def _margin_reads(ctx, inp, man):
    """inputs.json keeps the day each source was last read. A source whose last good read is too old, by its own rule."""
    R = inp.get('read') or {}
    try:
        SP = ctx.web.json(raw(MARGIN, 'data/state_polls.json'))
        newest_state = max((p.get('end') or '' for p in SP.get('polls') or []), default=None) or None
    except Failed:
        newest_state = None
    tp_live_fresh = ctx.data.get('tp_live_fresh')
    rules = [  # source key, name, component, days before it counts, severity, comparison-only
        ('state_polls', 'State polls (PollResults.org and VoteHub)', 'State polls', 2, 'ACTION', False),
        ('live', "Tipping Point's live feed (national polls, approval, nominees)", 'Tipping Point upstream', 1, 'ACTION', False),
        ('nowcast', "Tipping Point's Nowcast", 'Tipping Point upstream', 1, 'ACTION', False),
        ('odds', 'Betting odds (electionbettingodds.com)', 'Comparisons', 2, 'WATCH', True),
        ('keys', 'Misery and Momentum keys feed', 'Comparisons', 2, 'WATCH', True),
        ('markets', 'Prediction markets', 'Prediction markets (comparison only)', 2, 'WATCH', True),
        ('economy', 'Economic figures for the Research tab (FRED, the forecasters\' survey)', 'Research data', 2, 'WATCH', True),
    ]
    for k, name, comp, limit, sev, comparison in rules:
        last = R.get(k); old = ctx.days_old(last)
        obs = {'state_polls': newest_state and f'newest poll ended {newest_state}',
               'live': (((man or {}).get('upstream') or {}).get('tipping_point_live') or {}).get('as_of'), 'nowcast': (((man or {}).get('upstream') or {}).get('tipping_point') or {}).get('as_of'),
               'keys': (((man or {}).get('upstream') or {}).get('fifty_two_keys') or {}).get('date'), 'markets': (man or {}).get('markets_read'),
               'economy': ((((man or {}).get('research') or {}).get('economy') or {}).get('through')), 'odds': (inp.get('odds_listed') or {}).get('at')}.get(k)
        bad = old is None or old > limit
        ctx.source(MARGIN, name, last_read=last, latest=obs, rule=f'read at least every {limit} day{"s" if limit > 1 else ""}', health=(sev if bad else 'OK'))
        if not bad: continue
        if k == 'live' and tp_live_fresh is False:
            continue                                  # Tipping Point's own feed is old: reported once, there
        ctx.add(Finding(f'{MARGIN}/read/{k}', sev, MARGIN, comp, f'{name}: last read {say_day(last)} ({old if old is not None else "?"} days ago)', since=last,
                        link=repo_url(MARGIN, '/actions/workflows/update.yml'),
                        cause=(inp.get('economy_failed') if k == 'economy' and inp.get('economy_failed') else 'The source did not answer, or answered with something that failed a check (the hourly run\'s warnings say which).'),
                        working='The forecast does not use it: shown for comparison only.' if comparison else 'The forecast uses the last good copy.',
                        fix='Usually passes. If it lasts, the run\'s warnings name the source; RUNBOOK.md, When a run ends as failed.',
                        you='Nothing for now.' if comparison else 'Only if it lasts.'))
    lw = inp.get('lichtman_wiki') or {}
    ctx.data['lichtman_wiki'] = lw
    lr = lw.get('read'); old = ctx.days_old(lr)
    ctx.source(MARGIN, "Lichtman's 2028 ratings (Wikipedia)", last_read=lr, latest='none published yet' if not (lw.get('seen') or {}).get('row') else 'a 2028 row', rule='read once a day',
               health='WATCH' if (old is None or old > 2) else 'OK')
    if old is None or old > 2:
        ctx.add(Finding(f'{MARGIN}/read/lichtman', 'WATCH', MARGIN, 'Research data', f"Lichtman's ratings on Wikipedia last read {say_day(lr)}", since=lr,
                        working='Research tab only; the forecast does not use it.', fix='Usually passes; if it lasts, lichtman.py may need to learn a new table layout.'))
    seen = lw.get('seen') or {}
    if seen.get('row') and lw.get('shown') != seen.get('row') and (ctx.days_old(seen.get('since')) or 0) >= 2:
        ctx.add(Finding(f'{MARGIN}/lichtman-not-shown', 'ACTION', MARGIN, 'Research data', f"Lichtman's 2028 ratings are on Wikipedia since {say_day(seen.get('since'))} and not yet shown",
                        since=seen.get('since'), link=repo_url(MARGIN, '/blob/main/lichtman.py'), cause='A row shown on two different days should have been taken in.',
                        fix='Check the Research tab and the hourly run\'s log for "Lichtman"; lichtman.py may need a hand.', you='Yes: ask for a look in a chat.'))


# ===================================================================================================== Fifty-Two Keys
def keys(ctx):
    K = ctx.data.get('served', {}).get(FTK) or _get(ctx, site_file(FTK, 'keys.json'), 'keys.json', FTK, 'Keys feed')
    U = _get(ctx, raw(FTK, 'data/update_log.json'), 'data/update_log.json', FTK, 'Keys feed')
    if not K: return
    ctx.data['keys'] = K
    link = repo_url(FTK, '/actions/workflows/update.yml')
    date = K.get('date'); old = ctx.days_old(date)
    ctx.comp(FTK, 'Keys and the 2028 run-ahead', last_forecast=date, link=link, next_note='each hourly check that finds something new, and the first of each day',
             value=(lambda f: f"The call: the {({'D': 'Democrats', 'R': 'Republicans'}).get(f.get('call'), 'none yet')}, {f.get('status')}; the keys: {f.get('band') or 'not read'}"
                    if f else (f"Republicans win in {100 * K['above_half']:.0f}% of runs" if chance(K.get('above_half')) else None))(K.get('forecast')))
    if old is None or old > 1:
        ctx.add(Finding(f'{FTK}/date', 'ACTION', FTK, 'Keys and the 2028 run-ahead', f'keys.json is dated {say_day(date)}, older than yesterday', since=date, link=link,
                        cause='The first check of each day always goes through; none has since.', working='The page shows the last count, with its date.',
                        fix='See the hourly check\'s runs: the latest failure says why.'))
    bad = check_keys(K)
    if bad:
        ctx.add(Finding(f'{FTK}/invalid', 'ACTION', FTK, 'Keys and the 2028 run-ahead', 'keys.json does not add up: ' + '; '.join(bad[:4]), detail='\n'.join(bad[:20]),
                        link=site_file(FTK, 'keys.json'), cause='The count, the keys or the run-ahead were written inconsistently.', you='Yes: ask for a look in a chat.'))
    calls = K.get('calls') or {}
    held = [k for k, c in calls.items() if c.get('status') == 'held']
    if held:
        why = '; '.join(f"{k}: {(calls[k].get('why') or '')[:100]}" for k in held[:6])
        ctx.add(Finding(f'{FTK}/held', 'WATCH', FTK, 'Keys', f'{len(held)} key{"s are" if len(held) > 1 else " is"} held: {", ".join(held[:8])}', detail=why,
                        link=SITES[FTK]['url'], notify_after=6 * 60, cause='Its evidence is late, or two sources disagree. A held key keeps its chance and is never counted as no.',
                        working='Every other key is called as usual.', fix='Usually nothing: the next run looks again (RUNBOOK.md, Exceptions).', you='Only if it lasts: RUNBOOK.md says when an entry by hand is needed.'))
    # D01: the House seats key is final once the new Congress's list is read (from January 10, 2027)
    d01 = calls.get('D01') or {}
    if ctx.today >= dt.date(2027, 1, 10) and not d01.get('final'):
        sev = 'ACTION' if ctx.today >= dt.date(2027, 2, 1) else 'WATCH'
        ctx.add(Finding(f'{FTK}/d01', sev, FTK, 'Keys', 'D01 (House seats after the midterm) is not final yet', since='2027-01-10',
                        link=repo_url(FTK, '/blob/main/data/congress_seats.csv'), cause='The list of sitting members (congress-legislators) has not reached 430 members of the new Congress, or it was not read.',
                        fix='Look at facts.py\'s line in the run log; the list fills in during January.', you='Nothing yet.' if sev == 'WATCH' else 'Yes: ask for a look in a chat.'))
    # the outlook from the forecasters' survey
    o = K.get('outlook_from') or {}
    ctx.source(FTK, "Forecasters' survey (Philadelphia Fed)", last_read=(U or {}).get('economy_read'), latest=o.get('date'), rule=f"next survey by {o.get('next_survey_by')}",
               health='WATCH' if o.get('stale') else 'OK')
    if o.get('stale'):
        ctx.add(Finding(f'{FTK}/survey', 'WATCH', FTK, 'Economic outlook', f"A newer forecasters' survey was due by {say_day(o.get('next_survey_by'))} and has not been read",
                        link=repo_url(FTK, '/blob/main/outlook.py'), cause='The survey is late, or its table changed shape.', working='The older outlook is used and labelled with its date.',
                        fix='The run log\'s line starting "The outlook:" says which. A new layout is taught to outlook.py.'))
    # economic releases: the newest month of each series, against how far behind it normally runs
    through = K.get('through') or {}; late = []
    for s, v in through.items():
        if s in ('approval_polls',) or not v: continue
        if s == 'quarterly':
            m = re.match(r'(\d{4}) Q(\d)', v)
            if m:
                behind = months_between(f'{m.group(1)}-{3 * int(m.group(2)) - 2:02d}', ctx.today)
                if behind > 8: late.append(f'{s} through {v}')
            continue
        mm = _month(v)
        if mm and months_between(mm, ctx.today) > 3: late.append(f'{s} through {v}')
    ctx.source(FTK, 'Economic series (FRED and the agencies)', last_read=((U or {}).get('read_on') or {}).get('economy'), latest=', '.join(f'{k} {v}' for k, v in list(through.items())[:4]) + '…',
               rule='each series within three months', health='WATCH' if late else 'OK')
    if late:
        ctx.add(Finding(f'{FTK}/releases', 'WATCH', FTK, 'Economic data', f'{len(late)} series run further behind than usual: ' + ', '.join(late[:6]), notify_after=24 * 60,
                        link=SITES[FTK]['url'], cause='A release is late (as in the 2025 shutdown) or a series stopped updating at FRED.',
                        working='Each key uses the newest figure it has; a key that needs a missing figure stays open.', fix='Nothing unless one stays behind for months.'))
    _votehub(ctx)
    if U:
        ro = U.get('read_on') or {}
        for k, name in (('polls', 'Approval polls (VoteHub)'), ('economy', 'Economic series (FRED)')):
            o2 = ctx.days_old(ro.get(k))
            if k == 'polls': ctx.source(FTK, name, last_read=ro.get(k), latest=(ctx.seen('votehub') or {}).get('newest') and f"newest poll ended {ctx.seen('votehub')['newest']}", rule='read every run', health='ACTION' if (o2 is None or o2 > 2) else 'OK')
            if o2 is None or o2 > 2:
                ctx.add(Finding(f'{FTK}/read/{k}', 'ACTION', FTK, 'Data collection', f'{name}: last read {say_day(ro.get(k))}', since=ro.get(k), link=link,
                                cause='The source has not answered for days (the run fails once a day and names it).', working='The last good figures are used.',
                                fix='RUNBOOK.md, When a run ends as failed: "Not read for N days".'))
        if U.get('held'):
            ctx.data['keys_figures_held'] = U.get('held')
    # the closing deadline
    c = K.get('count') or {}
    if c.get('closes') and c.get('closes') != '2028-08-01':
        ctx.add(Finding(f'{FTK}/deadline', 'WATCH', FTK, 'Keys', f"The count now closes on {c.get('closes')}, not 2028-08-01", cause='The closing date was changed in calls.py.', you='Confirm it was meant.'))
    if ctx.today >= dt.date(2028, 8, 2) and not c.get('closed'):
        ctx.add(Finding(f'{FTK}/not-closed', 'ACTION', FTK, 'Keys', 'The count should have closed on August 1, 2028 and has not', since='2028-08-02', link=link,
                        cause='No run has gone through since the deadline, or the date rule failed.', fix='Run the workflow by hand; if the count still is not closed, ask for a look.'))


def _votehub(ctx):
    """VoteHub's approval feed, as Fifty-Two Keys last saved it: the newest poll in it. Read every six hours (the file is
    large). Approval matters most in June 2028, when both sites score it."""
    v = ctx.seen('votehub') or {}
    if (ctx.age_h(v.get('at')) or 99) >= 6:
        try:
            A = ctx.web.json(raw(FTK, 'data/approval_polls.json'))
            v = {'at': iso(ctx.now), 'fetched': A.get('fetched'), 'newest': max(((p.get('end') or p.get('end_date') or '')[:10] for p in A.get('polls') or []), default=None), 'n': len(A.get('polls') or [])}
            ctx.remember('votehub', v)
        except Failed as e:
            ctx.note(f'VoteHub copy not read ({e})')
    o = ctx.days_old(v.get('newest'))
    june = dt.date(2028, 5, 15) <= ctx.today <= dt.date(2028, 7, 31)
    sev = 'OK' if (o is None or o <= 10) else ('ACTION' if june else 'WATCH')
    ctx.source('all', 'Approval polls (VoteHub feed)', last_read=v.get('fetched'), latest=v.get('newest') and f"newest poll ended {v['newest']}", rule='a new poll within ten days', health=sev)
    if sev != 'OK':
        ctx.add(Finding('all/votehub-old', sev, 'all', 'Approval polls (VoteHub)', f"VoteHub's newest approval poll ended {say_day(v.get('newest'))} ({o} days ago), though the feed was read {say_day(v.get('fetched'))}",
                        link='https://polling.votehub.com/polls?poll_type=approval&subject=Donald%20Trump', notify_after=3 * 24 * 60 if not june else 0,
                        cause='VoteHub has not added polls (it is kept up by hand by its owners), or its feed changed.',
                        working="Tipping Point also reads PollResults.org, so its approval average keeps up; Misery and Momentum reads only VoteHub, which matters for June 2028's approval key.",
                        fix='Compare with VoteHub\'s own site; if VoteHub has stopped, a second feed for Misery and Momentum would need adding (ask in a chat).',
                        you='Nothing yet.' if not june else 'Yes: June approval is scored now; ask for a look in a chat.'))


def _month(v):
    v = str(v)
    if re.match(r'^\d{4}-\d{2}', v): return v[:7]
    try: return dt.datetime.strptime(v, '%B %Y').strftime('%Y-%m')
    except ValueError: return None


def check_keys(K):
    bad = []
    calls = K.get('calls') or {}; ch = K.get('chances') or {}
    if K.get('keys') != 52: bad.append(f"{K.get('keys')} keys, not 52")
    if sorted(calls) != KEY_IDS: bad.append(f'calls for {len(calls)} keys; missing {sorted(set(KEY_IDS) - set(calls))[:6]}')
    for k, c in calls.items():
        st = c.get('status')
        if st not in STATUSES: bad.append(f'{k}: status {st!r}')
        elif st in ('settled', 'provisional') and not isinstance(c.get('value'), bool): bad.append(f'{k}: {st} without a yes or no')
        elif st in ('unresolved', 'held') and not chance(ch.get(k)): bad.append(f'{k}: open without a chance ({ch.get(k)})')
    cnt = K.get('count') or {}
    for st in STATUSES:
        n = sum(1 for c in calls.values() if c.get('status') == st)
        if cnt.get(st) is not None and cnt.get(st) != n: bad.append(f'the count says {cnt.get(st)} {st}, the calls {n}')
    lk = K.get('likely') or {}
    if not chance(lk.get('index')): bad.append(f"likely index {lk.get('index')}")
    for a in ('mean', 'median', 'p25', 'p75', 'above_half'):
        if not chance(K.get(a)): bad.append(f'{a} {K.get(a)}')
    if all(chance(K.get(a)) for a in ('p25', 'median', 'p75')) and not (K['p25'] - 1e-6 <= K['median'] <= K['p75'] + 1e-6): bad.append('quartiles out of order')
    if not (num(K.get('sd')) and 0 < K['sd'] <= 0.5): bad.append(f"spread {K.get('sd')}")
    dist = K.get('index_dist') or []
    if dist and abs(sum(b for _, b in dist) - 1) > 0.01: bad.append(f'the run-ahead adds up to {sum(b for _, b in dist):.3f}')
    hz = K.get('horizon') or {}; closes = (K.get('count') or {}).get('closes')
    if closes and K.get('date') and hz.get('days_to_close') is not None and not (K.get('count') or {}).get('closed'):
        want = (day(closes) - day(K['date'])).days
        if abs(want - hz['days_to_close']) > 1: bad.append(f"the Look Ahead counts {hz['days_to_close']} days to the close, not {want}")
    return bad


# ===================================================================================================== Tipping Point
def tipping(ctx):
    L = ctx.data.get('served', {}).get(TP) or _get(ctx, site_file(TP, 'live.js'), 'live.js', TP, 'Live feed', js=True)
    N = _get(ctx, site_file(TP, 'nowcast.js'), 'nowcast.js', TP, 'Nowcast', js=True)
    W = _get(ctx, site_file(TP, 'watch.json'), 'watch.json', TP, "Authors' publications")
    link = repo_url(TP, '/actions/workflows/update.yml')
    _tp_sources(ctx)
    frozen = bool(((L or {}).get('academic') or {}).get('fixed'))
    ctx.data['tp_frozen'] = frozen
    if L:
        ctx.data['live'] = L
        old = ctx.days_old(L.get('as_of')); ctx.data['tp_live_fresh'] = not (old is None or old > 1)
        ctx.comp(TP, 'Live feed (polls, approval, nominees)', last_forecast=L.get('generated_at'), as_of=L.get('as_of'), link=site_file(TP, 'live.js'),
                 next_note='each hourly check that finds something new, and the first of each day, through Election Day')
        if old is None or old > 1:
            ctx.add(Finding(f'{TP}/live-date', 'ACTION', TP, 'Live feed (polls, approval, nominees)', f"The live feed is dated {say_day(L.get('as_of'))}, more than a day old",
                            since=L.get('as_of'), link=link, cause='The first check of each day writes it; none has gone through since' + (' (the academic forecast is fixed, which is meant; the live feed is not)' if frozen else '') + '.',
                            working='The Margin keeps using the last copy it read.', fix='See the hourly check\'s runs: the latest failure says why.'))
        a = L.get('approval') or {}
        if not (num(a.get('approve')) and num(a.get('disapprove')) and 0 < a['approve'] < 100 and 0 < a['disapprove'] < 100 and a['approve'] + a['disapprove'] <= 100.5):
            ctx.add(Finding(f'{TP}/live-invalid', 'ACTION', TP, 'Live feed (polls, approval, nominees)', f"The live feed's approval does not make sense: {a.get('approve')} / {a.get('disapprove')}",
                            link=site_file(TP, 'live.js'), you='Yes: ask for a look in a chat.'))
        h2h = L.get('h2h') or {}
        if h2h.get('stale'):
            ctx.add(Finding(f'{TP}/h2h-stale', 'WATCH', TP, 'Live feed (polls, approval, nominees)', "The 2028 polls come from the last good copy: PollResults' feed was not read",
                            link=link, notify_after=12 * 60, working='The polls already held are used; they age out of the window as usual.', fix='Usually passes.'))
        newest = max((p.get('date') or '' for p in h2h.get('polls') or []), default=None)
        lim = 21 if ctx.today >= dt.date(2028, 3, 1) else 75
        o = ctx.days_old(newest)
        ctx.source(TP, '2028 head-to-head polls (PollResults.org)', last_read=_tp_last_ok(ctx, 'PollResults 2028 polls'), latest=newest, rule=f'newest poll within {lim} days', health='WATCH' if (o is not None and o > lim) else 'OK')
        if o is not None and o > lim:
            ctx.add(Finding(f'{TP}/h2h-old', 'WATCH', TP, 'Live feed (polls, approval, nominees)', f'The newest 2028 head-to-head poll is from {say_day(newest)} ({o} days ago)',
                            notify_after=24 * 60, cause='Few polls are taken this far out, or the feed stopped bringing new ones.', fix='Compare with PollResults.org\'s own list.'))
    if N:
        ctx.data['nowcast'] = N
        bad = check_nowcast(N)
        if bad:
            ctx.add(Finding(f'{TP}/nowcast-invalid', 'ACTION', TP, 'Nowcast', 'The Nowcast does not add up: ' + '; '.join(bad[:4]), detail='\n'.join(bad[:20]),
                            link=site_file(TP, 'nowcast.js'), you='Yes: ask for a look in a chat.'))
        old = ctx.days_old(N.get('as_of'))
        ctx.comp(TP, 'Nowcast (the two academic models)', last_forecast=N.get('generated_at'), as_of=N.get('as_of'), link=site_file(TP, 'nowcast.js'),
                 next_note='fixed on August 6, 2028' if frozen else 'each hourly check that finds something new, and the first of each day',
                 value=f"Democrats {100 * N['summary']['pDemWin']:.1f}%" if chance((N.get('summary') or {}).get('pDemWin')) else None, frozen=frozen)
        if not frozen and (old is None or old > 1):
            ctx.add(Finding(f'{TP}/nowcast-date', 'ACTION', TP, 'Nowcast (the two academic models)', f"The Nowcast is dated {say_day(N.get('as_of'))}, older than yesterday",
                            since=N.get('as_of'), link=link, cause='The first check of each day always runs the models; none has gone through since.',
                            working='The site shows the last Nowcast with its date.', fix='See the hourly check\'s runs: the latest failure says why.'))
        _tp_method(ctx, N)
        _tp_economy(ctx, N)
        _civiqs(ctx, N)
    if W is not None:
        _watch(ctx, W, L, N)


def check_nowcast(N):
    bad = []; s = N.get('summary') or {}
    for k in ('pDemWin', 'pTie'):
        if not chance(s.get(k)): bad.append(f'{k} {s.get(k)}')
    if not (num(s.get('demPopular')) and 20 < s['demPopular'] < 80): bad.append(f"national share {s.get('demPopular')}")
    if not (num(s.get('demEvPoint')) and 0 <= s['demEvPoint'] <= 538): bad.append(f"electoral votes {s.get('demEvPoint')}")
    h = N.get('evHistogram') or []
    if len(h) != 539: bad.append(f'{len(h)} entries in the electoral-vote histogram, not 539')
    elif sum(h) > 0 and chance(s.get('pDemWin')):
        p = sum(h[270:]) / sum(h)
        if abs(p - s['pDemWin']) > 0.005: bad.append(f"the histogram gives {p:.3f} for a Democratic win and the summary {s['pDemWin']:.3f}")
    S = N.get('states') or []
    if len(S) != 56: bad.append(f'{len(S)} states and districts, not 56')
    ev = sum(x.get('ev') or 0 for x in S)
    if S and ev != 538: bad.append(f'the electoral votes add up to {ev}')
    for x in S:
        if not (num(x.get('demShare')) and 0 < x['demShare'] < 100) or not chance(x.get('pDem')): bad.append(f"{x.get('abbr')}: share {x.get('demShare')}, chance {x.get('pDem')}")
    for m in ('enns', 'desart'):
        v = (N.get('models') or {}).get(m)
        if v is not None and not (num(v.get('demPopular')) and 20 < v['demPopular'] < 80 and chance(v.get('pDemWin'))): bad.append(f'{m}: {v}')
    a = N.get('approval') or {}
    if not (num(a.get('approve')) and num(a.get('disapprove')) and a['approve'] + a['disapprove'] <= 100.5): bad.append(f"approval {a.get('approve')} / {a.get('disapprove')}")
    return bad


def _tp_method(ctx, N):
    A = N.get('approval') or {}
    # How the Nowcast is made: the simulations, which surveys the approval average reads, whether it pools every poll by
    # its size (as the paper pools its window) and how many days its trailing window covers. Only what both runs recorded
    # is compared, so a field added here later is not taken for a change.
    m = {'simulations': (N.get('summary') or {}).get('simulations'), 'basis': A.get('basis'), 'sources': A.get('paper_sources'),
         'pooled': A.get('pooled'), 'days': A.get('trend_days')}
    was = ctx.seen('tp_method')
    if was and any(k in was and was[k] != v for k, v in m.items()):
        ctx.remember('tp_method_changed', {'at': iso(ctx.now), 'was': was, 'now': m})
    ctx.remember('tp_method', m)
    ch = ctx.seen('tp_method_changed')
    age = ctx.age_h(ch['at']) if ch else None
    if age is not None and age < 72:          # from the run that sees the change (an age of 0 counts)
        ctx.add(Finding(f'{TP}/method', 'WATCH', TP, 'Nowcast (the two academic models)', f"How the Nowcast is made changed: {ch['was']} to {ch['now']}"[:240], since=ch['at'],
                        link=repo_url(TP, '/commits/main'), cause='A change to the code or the settings (pipeline/config.json).', you='A look: was it meant?'))


def _tp_economy(ctx, N):
    e = N.get('economy') or {}; thr = e.get('through')
    behind = months_between(thr, ctx.today) if thr else None
    sev = 'ACTION' if (behind is not None and behind >= 5) else 'WATCH' if (behind is not None and behind >= 4) else 'OK'
    ctx.source(TP, 'State economic indexes (FRED, or the Philadelphia Fed\'s own file)', last_read=_tp_last_ok(ctx, 'FRED state indexes'), latest=thr,
               rule='released monthly, about five weeks after the month; at most three months behind', health=sev, note=e.get('source'))
    if sev != 'OK':
        ctx.add(Finding(f'{TP}/economy-old', sev, TP, 'Economic data', f'The state economic indexes run only through {thr} ({behind} months behind)', notify_after=24 * 60,
                        link=site_file(TP, 'nowcast.js'), cause='Neither FRED nor the Philadelphia Fed\'s own file has a newer month, or neither was read.',
                        working='The models use the newest month held.', fix='Check whether the Philadelphia Fed has published (its state coincident indexes page); if it has, the run log says why it was not read.'))


def _civiqs(ctx, N):
    sd = (N.get('approval') or {}).get('state_data') or {}
    as_of = sd.get('as_of'); old = ctx.days_old(as_of)
    sev = 'ACTION' if (old is not None and old >= CIVIQS_ACTION) else 'WATCH' if (old is not None and old >= CIVIQS_WATCH) else 'OK'
    due = (day(as_of) + dt.timedelta(days=CIVIQS_WATCH)) if as_of else None
    ctx.source(TP, 'State approval (Civiqs, saved by hand)', last_read=as_of, latest=as_of, rule=f'a new copy every four weeks; due {say_day(due)}', health=sev)
    how = ('Open civiqs.com/results/approve_president_trump_2025, press Ctrl+U (Cmd+Option+U on a Mac), save the page (Ctrl+S), '
           'then upload the file to pipeline/inbox in tipping-point (Add file, Upload files, Commit changes). The run that follows does the rest.')
    ctx.manual.append({'what': 'Upload a new Civiqs page to Tipping Point', 'due': iso(when(due)) if due else None, 'severity': sev,
                       'why': f'The state approval copy runs through {say_day(as_of)} ({old} days old).' if old is not None else 'The date of the copy is unknown.', 'how': how})
    if sev != 'OK':
        ctx.add(Finding(f'{TP}/civiqs', sev, TP, 'State approval (Civiqs)', f'The Civiqs state approval copy is {old} days old (through {say_day(as_of)})', since=as_of,
                        link='https://github.com/KA82205/tipping-point/tree/main/pipeline/inbox', cause='It is kept up by hand: Civiqs turns automatic reads away.',
                        working='The models use the copy held; nothing breaks as it ages, the state gaps just grow older.', fix=how,
                        you='Yes: save the Civiqs page and upload it (two minutes).', ask=True))


AUTHOR_MODEL = {'the long-range model': 'desart', 'the approval-and-economy model': 'enns'}


def _watch(ctx, W, L, N):
    """The watch for the authors' own 2028 forecasts. A publication found is not taken as the forecast until it is
    verified: one in PS: Political Science & Politics with 2028 and 'forecast' in its title is very likely the forecast;
    anything else is only reported."""
    looked = W.get('looked'); old = ctx.days_old(looked)
    ctx.source(TP, "Authors' publications (Crossref)", last_read=looked, latest=f"{len(W.get('found') or [])} found", rule='looked for once a day', health='WATCH' if (old is None or old > 2) else 'OK')
    if old is None or old > 2:
        ctx.add(Finding(f'{TP}/watcher', 'WATCH', TP, "Authors' publications", f"The watch for the authors' 2028 forecasts last looked {say_day(looked)}", since=looked,
                        link=site_file(TP, 'watch.json'), cause='Crossref did not answer, or the step stopped running.', fix='Usually passes; the hourly run\'s log has a line "Authors\' publications".'))
    sources = ((L or {}).get('academic') or {}).get('sources') or (N or {}).get('model_sources') or {}
    for w in W.get('found') or []:
        model = AUTHOR_MODEL.get(w.get('model'), w.get('model'))
        verified = bool(re.search(r'Political Science', w.get('where') or '') and re.search(r'forecast', w.get('title') or '', re.I) and '2028' in (w.get('title') or ''))
        put_in = sources.get(model) == "authors' forecast"
        key = f"{TP}/authors/{model}" if verified else f"{TP}/publication/{re.sub(r'[^a-z0-9]+', '-', (w.get('url') or w.get('title') or '').lower())[-60:]}"
        if put_in: continue
        if verified:
            ctx.manual.append({'what': f"Put in the authors' 2028 forecast ({model})", 'severity': 'ACTION', 'why': f"{w.get('title')} ({w.get('published')})",
                               'how': 'Give the article (or its table) in a chat; it goes in with pipeline/put_in.py.'})
        ctx.add(Finding(key, 'ACTION' if verified else 'WATCH', TP, "Authors' publications",
                        (f"The authors' own 2028 forecast appears to be out and is not in yet: {w.get('title')}" if verified else f"A publication by the authors mentions 2028: {w.get('title')}")[:220],
                        detail=f"{', '.join(w.get('authors') or [])}; {w.get('where')}; {w.get('published')}; {w.get('url')}", since=w.get('published'), link=w.get('url'),
                        cause='Found by the daily watch (Crossref).', working="The site runs its own reading of the method until the authors' forecast is put in.",
                        fix='Give the article (or its table of state forecasts) in a chat; it goes in with pipeline/put_in.py.' if verified else 'A look: is it the forecast? If not, nothing to do.',
                        you='Yes: hand the article over in a chat.' if verified else 'A look, when convenient.', notify_after=0))


def _tp_last_ok(ctx, source):
    return ((ctx.state.get('seen') or {}).get('tp_sources') or {}).get(source, {}).get('ok')


def _tp_sources(ctx):
    """Tipping Point does not publish when it last read each source; its runs say so in their logs, read in runs.py.
    The last good read and the last failure of each are kept here."""
    seen = ctx.state.setdefault('seen', {}).setdefault('tp_sources', {})
    for r in sorted((ctx.data.get('runs') or {}).get(TP) or [], key=lambda x: x['started'] or ''):
        for name, st in (r.get('sources') or {}).items():
            if name == '_': continue
            s = seen.setdefault(name, {})
            if st == 'ok' and (s.get('ok') or '') < r['started']: s['ok'] = r['started']
            elif st.startswith('failed') and (s.get('fail') or '') < r['started']: s['fail'], s['why'] = r['started'], st[8:]
    for name, s in seen.items():
        if name.startswith(('FRED', 'Crossref', 'PollResults 2028')): continue        # shown with their observations
        failing = (s.get('fail') or '') > (s.get('ok') or '')
        ctx.source(TP, name, last_read=s.get('ok'), latest=None, rule='read every hourly check', health='WATCH' if failing and (ctx.age_h(s.get('ok')) or 99) > 24 else 'OK',
                   note=f"last failure {s.get('fail')}: {s.get('why', '')}" if failing else None)
        if failing and (ctx.age_h(s.get('ok')) or 99) > 24:
            ctx.add(Finding(f'{TP}/source/{re.sub(r"[^a-z0-9]+", "-", name.lower())}', 'WATCH', TP, 'Data collection', f'{name}: no good read for {say_age(ctx.age_h(s.get("ok")))} ({s.get("why", "")[:100]})',
                            since=s.get('ok'), link=repo_url(TP, '/actions/workflows/update.yml'), cause='The source has not answered, or changed shape.',
                            working='The last good copy is used.', fix='The run log says what the source answered.'))


# ===================================================================================================== archives
ARCHIVES = [(MARGIN, 'docs/archive', ('index.json', 'notes.json', 'upstream')), (MARGIN, 'docs/archive/upstream', ()),
            (TP, 'docs/record', ('index.json',)), (FTK, 'archive', ('index.json',))]


def archives(ctx):
    """Kept forecasts are written once and never changed (each site's readme). Each file's content is remembered and any
    later change or removal is reported; new files are simply added."""
    known = ctx.state.setdefault('archives', {})
    for repo, path, skip in ARCHIVES:
        try:
            tree = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/git/trees/main:{path}')
        except Failed as e:
            ctx.note(f'{repo}/{path}: not listed ({e})'); continue
        now = {t['path']: t['sha'] for t in tree.get('tree') or [] if t.get('type') == 'blob' and t['path'] not in skip}
        was = known.get(f'{repo}/{path}') or {}
        gone = [f for f in was if f not in now]; changed = [f for f in was if f in now and now[f] != was[f]]
        key = f'{repo}/archive-changed/{path}'
        ack = (((ctx.state.get('incidents') or {}).get('open') or {}).get(key) or {}).get('acknowledged')
        if (gone or changed) and not ack:
            ctx.add(Finding(key, 'ACTION', repo, 'Archive', f'{len(gone) + len(changed)} kept file(s) in {path} were changed or removed',
                            detail='\n'.join([f'removed: {f}' for f in gone[:10]] + [f'changed: {f}' for f in changed[:10]]), link=repo_url(repo, f'/commits/main/{path}'),
                            cause='A commit rewrote or deleted a kept forecast. The archive is meant never to change.',
                            fix='Restore the files from the commit before the change (git show <commit>^:<file>). If the change was meant, close the issue: the monitor then takes the files as they are.',
                            you='Yes: confirm whether it was meant.'))
            known[f'{repo}/{path}'] = dict(now, **{f: was[f] for f in gone + changed})     # still reported until restored or accepted
        else:
            known[f'{repo}/{path}'] = now
        ctx.data.setdefault('archive_counts', {})[f'{repo}/{path}'] = len(now)
