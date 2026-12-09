"""The monitor of the three sites (The Margin, Tipping Point, Fifty-Two Keys).

Where it runs: GitHub Actions, in this repository (the workflow Monitor, .github/workflows/monitor.yml), after each of The
Margin's hourly checks, on GitHub's own schedule as a second way in, and when started by hand or by an outside clock. It
needs no computer of anyone's and no chat to be open. What it reads it reads as the public does (the sites, their files,
GitHub's public record of runs); what it keeps between runs is on the branch `ops` of this repository:
    status.json   everything the dashboard (docs/ops.html) shows, for people and programs
    state.json    what it must remember: incidents, runs already read, files of the archives, its own tries

What it checks: ops/runs.py (runs, the outside clock, deployments, the sites answering), ops/sites.py (every file the sites
publish: shape, sense, dates, sources), ops/dates.py (dates ahead, Lichtman, Norpoth). What it does about a finding:
ops/recover.py (puts right what it safely can) and ops/incidents.py (notifies through GitHub issues, once, and says when
it clears). Who watches the monitor: Tipping Point's and Fifty-Two Keys' hourly runs read its report, wake it when it has
been quiet for three hours, and after seven Tipping Point's run is marked failed three times a day, so that GitHub e-mails.
An outside alarm is optional (the HEALTHCHECK_URL secret, healthchecks.io): only it would notice GitHub Actions stopping
altogether. RUNBOOK.md, Monitoring, says what each finding means.

    python ops/monitor.py --state DIR              one run: DIR/state.json in, DIR/state.json and DIR/status.json out
    python ops/monitor.py --state DIR --dry-run    the same, with no issue, no recovery and no ping (to try it)
    python ops/monitor.py --state DIR --gate EVENT say whether a run is due (the workflow asks before each run)

It never changes a forecast, a method, a model's data or an archive, and never prints a secret.
"""
import argparse, datetime as dt, hashlib, json, os, sys, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or '.') != HERE]     # run as a script, ops/ itself must not hide Python's own modules
sys.path.insert(0, os.path.dirname(HERE))
from ops import base, dates, incidents, recover, runs, sites                               # noqa: E402
from ops.base import NAMES, RANK, SITES, UTC, Ctx, Finding, iso, say_time, when             # noqa: E402
from ops.web import Web                                                                     # noqa: E402

STEPS = [runs.main_workflows, runs.margin_jobs, runs.workflow_states, runs.pages, sites.tipping, sites.keys, sites.margin,
         sites.archives, dates.lichtman, dates.milestones, runs.inactivity]
SAVE_EVERY_H = 2          # status.json is saved when something changes, and at least this often
GATE_MIN = {'workflow_run': 40, 'schedule': 20, 'told': 30, 'clock': 10, 'hand': 0}


def run(web, state, now=None, issues=None, dry=False, deadman=False, tests_ok=True):
    """One pass over everything. Returns (ctx, status, whether to save)."""
    now = now or dt.datetime.now(UTC)
    ctx = Ctx(now=now, web=web, state=state)
    ctx.data['deadman'] = deadman
    try:
        base.settle(web)                                          # which name each renamed repository has on GitHub
    except Exception as e:                                        # noqa: BLE001
        ctx.errors.append(f'base.settle: {type(e).__name__}: {e}')
    for step in STEPS:
        try:
            step(ctx)
        except Exception as e:                                    # noqa: BLE001  one check never stops the others
            ctx.errors.append(f'{step.__module__.split(".")[-1]}.{step.__name__}: {type(e).__name__}: {e}')
            ctx.note(traceback.format_exc(limit=3))
    _self(ctx, deadman, tests_ok)
    if os.environ.get('MONITOR_TEST_NOTICE') == 'true':          # started by hand to try the notifications: closed by the next runs
        ctx.add(Finding('monitor/test', 'WATCH', 'monitor', 'The monitor', 'A test notification: the monitor can open, update and close issues',
                        cause='Asked for by hand (Run workflow, "Send a test notification").', working='Everything: this is only a test.',
                        fix='Nothing. The next two runs close it.', you='Nothing: if this reached you by e-mail or in the GitHub app, notifications work.', ask=True))
    done = recover.act(ctx, dry=dry)
    done += incidents.process(ctx, issues)
    st = status(ctx, done)
    digest = hashlib.sha256(json.dumps(_material(st), sort_keys=True).encode()).hexdigest()[:16]
    last = when(state.get('saved_at'))
    save = bool(done) or digest != state.get('saved_digest') or last is None or (now - last).total_seconds() >= SAVE_EVERY_H * 3600
    state['checked_at'] = iso(now)
    if save: state.update(saved_at=iso(now), saved_digest=digest)
    return ctx, st, save


def _self(ctx, deadman, tests_ok):
    """The monitor's own health: checks that could not run, its own tests, GitHub's allowance and notices."""
    lasting = lambda key: (ctx.age_h((((ctx.state.get('incidents') or {}).get('open') or {}).get(key) or {}).get('first_seen')) or 0) >= 24
    if ctx.errors:                                                 # a fault of the monitor's own that lasts a day needs fixing: ACTION
        ctx.add(Finding('monitor/checks', 'ACTION' if lasting('monitor/checks') else 'WATCH', 'monitor', 'The monitor', f'{len(ctx.errors)} of its checks could not run: ' + '; '.join(e[:80] for e in ctx.errors[:3]),
                        detail='\n'.join(ctx.errors[:10]), notify_after=6 * 60, link='https://github.com/KA82205/the-margin/actions/workflows/monitor.yml',
                        cause='A file changed shape in a way the monitor does not know, or GitHub did not answer.', working='Every other check ran.',
                        fix='The run log shows the error. The monitor needs a small fix (ask for it in a chat with the run\'s link).',
                        you='Only if it lasts a day: then ask for the fix in a chat with the run\'s link.'))
    if not tests_ok:
        ctx.add(Finding('monitor/tests', 'ACTION' if lasting('monitor/tests') else 'WATCH', 'monitor', 'The monitor', "The monitor's own tests failed", notify_after=6 * 60,
                        you='Only if it lasts a day: then ask for the fix in a chat with the run\'s link.',
                        link='https://github.com/KA82205/the-margin/actions/workflows/monitor.yml', cause='The monitor\'s code and what it checks no longer agree.',
                        working='The monitor still ran its checks.', fix='Open the run: the failing test names itself.'))
    if ctx.web.sunset:
        ctx.add(Finding('monitor/api-sunset', 'WATCH', 'monitor', 'GitHub API', 'GitHub says something the monitor reads will be withdrawn', detail='\n'.join(sorted(ctx.web.sunset)),
                        cause='GitHub announced a deprecation (Sunset or Deprecation header).', fix='The monitor needs updating before the date GitHub gives.'))
    if ctx.web.api_left is not None and ctx.web.api_left < 150:
        ctx.add(Finding('monitor/api-budget', 'WATCH', 'monitor', 'GitHub API', f'Only {ctx.web.api_left} of GitHub\'s hourly requests are left', notify=False,
                        cause='This repository\'s workflows share 1,000 requests an hour.', working='Checks that cannot read skip a run.'))
    ctx.data['deadman'] = deadman          # optional: an outside alarm at healthchecks.io, if HEALTHCHECK_URL is ever saved


def status(ctx, done):
    """What the dashboard shows."""
    worst = {}
    for f in ctx.findings:
        k = (f.site, f.component)
        if RANK[f.severity] > RANK.get(worst.get(k, 'OK'), 0): worst[k] = f.severity
    hourly = {c['site']: c for c in ctx.components if c['name'] == 'Hourly check'}
    for c in ctx.components:
        if not c.get('last_check') and c['site'] in hourly: c['last_check'] = hourly[c['site']].get('last_check')
        sev = worst.get((c['site'], c['name']), 'OK')
        if RANK[sev] > RANK[c.get('health', 'OK')]: c['health'] = sev
    opn = ctx.state.get('incidents', {}).get('open', {}); by_key = {}
    for f in ctx.findings:
        if f.key not in by_key or RANK[f.severity] > RANK[by_key[f.key].severity]: by_key[f.key] = f
    inc = []
    for key, f in by_key.items():
        i = opn.get(key, {}); d = f.as_dict()
        d.update(first_seen=i.get('first_seen'), since=i.get('since') or f.since, issue=i.get('issue') if (i.get('issue') or 0) > 0 else None,
                 notified=i.get('notified'), acknowledged=i.get('acknowledged', False))
        if d['issue']: d['issue_url'] = f'https://github.com/KA82205/the-margin/issues/{d["issue"]}'
        inc.append(d)
    inc.sort(key=lambda d: (-RANK[d['severity']], d.get('since') or ''))
    site_health = {s: 'OK' for s in list(SITES) + ['all', 'monitor']}
    for d in inc:
        if RANK[d['severity']] > RANK[site_health.get(d['site'], 'OK')]: site_health[d['site']] = d['severity']
    overall = max(site_health.values(), key=lambda s: RANK[s])
    manual, seen = [], set()
    for m in sorted(ctx.manual, key=lambda m: -RANK.get(m.get('severity', 'OK'), 0)):
        if m['what'] not in seen: seen.add(m['what']); manual.append(m)
    window = lambda m: (when(m['date']) - ctx.now).days
    miles = [m for m in sorted(ctx.milestones, key=lambda m: m['date']) if m['state'] not in ('done',) or -45 <= window(m) <= 0]
    recent = {}
    for repo, recs in (ctx.data.get('runs') or {}).items():
        recent[repo] = [{'started': r['started'], 'by': runs.KIND_WORDS.get(r.get('kind'), r.get('kind')), 'result': r['result'], 'url': r.get('url'),
                         'note': next((m for l, m in r.get('notes') or [] if l in ('failure', 'warning')), None)} for r in recs[:10]]
    return {
        'schema': 1, 'checked_at': iso(ctx.now), 'checked': say_time(ctx.now), 'health': overall,
        'monitor': {'run': os.environ.get('GITHUB_RUN_ID') and f"https://github.com/KA82205/the-margin/actions/runs/{os.environ['GITHUB_RUN_ID']}",
                    'api_calls': ctx.web.calls, 'api_left': ctx.web.api_left, 'errors': ctx.errors[:10], 'deadman': ctx.data.get('deadman', False),
                    'done': done, 'notes': [n for n in ctx.log if len(n) < 300][-15:], 'deprecated_actions': sorted(set(ctx.data.get('deprecated') or []))},
        'sites': {s: {'name': NAMES[s], 'url': SITES[s]['url'], 'health': site_health[s], 'components': [c for c in ctx.components if c['site'] == s]} for s in SITES},
        'shared': {'health': max(site_health['all'], site_health['monitor'], key=lambda x: RANK[x])},
        'incidents': inc,
        'recovered': sorted(ctx.state.get('incidents', {}).get('recovered', []), key=lambda r: r['recovered'], reverse=True)[:60],
        'manual': manual, 'sources': ctx.sources, 'milestones': miles, 'runs': recent,
    }


def _material(st):
    return {'h': st['health'], 'i': [(d['key'], d['severity'], d.get('issue')) for d in st['incidents']],
            'c': [(c['site'], c['name'], c['health']) for s in st['sites'].values() for c in s['components']],
            's': [(s['site'], s['name'], s['health']) for s in st['sources']], 'm': [(m['what'], m['state']) for m in st['milestones']],
            'r': [r['key'] for r in st['recovered']], 'manual': [m['what'] for m in st['manual']]}


def due(state, gate, now):
    """Is a run due? After a forecast check, not if one ran in the last 40 minutes; on GitHub's schedule, 20; from the
    outside clock, 10; by hand, always."""
    last = when(state.get('checked_at'))
    if last is None: return True
    return (now - last).total_seconds() / 60 >= GATE_MIN.get(gate, 0)


def ping(web, url, ok, text):
    """The optional outside alarm: tell healthchecks.io the monitor ran (or that it failed). The address is a secret and is
    never printed."""
    if not url: return 'not set up'
    try:
        status, _, _ = web.request(url.rstrip('/') + ('' if ok else '/fail'), method='POST', body={'summary': text[:500]})
        return 'told' if status == 200 else f'answered {status}'
    except Exception as e:                                        # noqa: BLE001
        return f'not reached ({type(e).__name__})'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--state', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--gate')
    ap.add_argument('--now')
    a = ap.parse_args(argv)
    os.makedirs(a.state, exist_ok=True)
    sp, out = os.path.join(a.state, 'state.json'), os.path.join(a.state, 'status.json')
    try:
        state = json.load(open(sp)) if os.path.exists(sp) else {}
    except ValueError:
        state = {}
    now = when(a.now) if a.now else dt.datetime.now(UTC)
    if a.gate:
        go = due(state, a.gate, now)
        print(f"The monitor last ran {state.get('checked_at') or 'never'}; " + ('a run is due.' if go else 'too soon for another.'))
        _output('go', 'true' if go else 'false'); return 0
    token = os.environ.get('GITHUB_TOKEN'); hc = None if a.dry_run else os.environ.get('HEALTHCHECK_URL')
    web = Web(token=token)
    issues = None if (a.dry_run or not token) else incidents.Issues(web)
    try:
        ctx, st, save = run(web, state, now, issues, dry=a.dry_run, deadman=bool(os.environ.get('HEALTHCHECK_URL')),
                            tests_ok=os.environ.get('MONITOR_TESTS', 'success') == 'success')
    except Exception:                                             # noqa: BLE001
        traceback.print_exc()
        if hc: print('Outside alarm:', ping(web, hc, False, 'the monitor stopped with an error'))
        return 1
    for path, obj in ((sp, state), (out, st)):
        tmp = path + '.tmp'; json.dump(obj, open(tmp, 'w'), indent=1, sort_keys=False); os.replace(tmp, path)
    _output('save', 'true' if save else 'false')
    print(f"{st['checked']}: {st['health']}. {len(st['incidents'])} open incident(s); {ctx.web.calls} requests; {ctx.web.api_left} left this hour.")
    for d in st['incidents']:
        print(f"  {d['severity']:6} {NAMES.get(d['site'], d['site'])}: {d['component']}: {d['summary'][:150]}" + (f" (issue #{d['issue']})" if d.get('issue') else ''))
    for d in st['monitor']['done']: print('  done:', d)
    for e in ctx.errors: print('  check error:', e[:300])
    if ctx.log: print('  notes:', *ctx.log[-8:], sep='\n    ')
    text = f"{st['health']}: " + '; '.join(f"{d['severity']} {d['site']}: {d['summary'][:80]}" for d in st['incidents'][:5])
    if hc: print('Outside alarm:', ping(web, hc, True, text if st['incidents'] else 'OK: nothing open'))
    return 0


def _output(k, v):
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f: f.write(f'{k}={v}\n')


if __name__ == '__main__':
    sys.exit(main())
