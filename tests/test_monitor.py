"""The monitor (ops/), against a world made up in this file: the three sites' files as they were on December 2, 2026
(tests/fixtures/monitor_world.json.gz) and GitHub's record of runs, made up around a chosen hour. Nothing is read from
the network and nothing is written outside a scratch folder. Each case breaks one thing and checks what the monitor makes
of it, and that it notifies once, at the right time, and says when it clears:

    a healthy hour                         nothing to report, nothing notified
    a repository renamed                   Misery and Momentum's, read under its new name and address once GitHub has it
    the outside clock stops                at all three sites (one incident), or at one
    a check fails                          listed as failed, or listed as passed with its update step failed; a failure that
                                           passes within the hour is never notified; one that lasts is, once
    a source fails or goes stale           The Margin's state polls, Fifty-Two Keys' polls, Civiqs at 28 and 35 days
    a file is malformed                    keys.json not JSON, the Nowcast short of states
    a job fails under a green parent       the Senate forecast's health file says it failed
    a deployment does not go through       the site behind its repository; the monitor asks Pages to publish again, and no
                                           more than its limits allow
    a token is refused                     a sister site's message to The Margin answered 401; the FEC key missing
    a milestone arrives                    the long-range model's freeze, D01, the authors' forecast
    Tipping Point freezes on purpose       not a failure; its live feed still has to keep up, and The Margin with it
    the polls on the issues run out        in The Margin's last hundred days, when its forecast reads them: none recent, none at
                                           all, or not read for days; nothing before they count or after the election
    an archived forecast is rewritten      reported until restored
    an issue closed by hand                counted as seen, notified again only if it gets worse

    python tests/test_monitor.py
"""
import copy, datetime as dt, gzip, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); os.chdir(ROOT)
from ops import monitor, incidents
from ops.web import Web
from ops.base import UTC, ET, MOVES

WORLD = json.load(gzip.open(os.path.join(HERE, 'fixtures', 'monitor_world.json.gz'), 'rt', encoding='utf-8'))
G = 'https://ka82205.github.io/'; R = 'https://raw.githubusercontent.com/KA82205/'
CLOCK = {'tipping-point': 12, 'fifty-two-keys': 22, 'the-margin': 42}
NODE = 'Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/checkout@v4.'


def t(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def z(x):
    return x.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


class World:
    """The three sites at one hour: their files (editable) and their runs on GitHub (made up hour by hour). renamed: Misery
    and Momentum's repository has its new name (misery-and-momentum), and its files are served only under it."""
    def __init__(self, now, renamed=False):
        self.renamed = renamed; self.mm = MOVES['fifty-two-keys'] if renamed else 'fifty-two-keys'
        move = lambda u: u.replace(G + 'fifty-two-keys/', G + self.mm + '/').replace(R + 'fifty-two-keys/', R + self.mm + '/')
        self.now = now; self.pages = {move(k): v for k, v in copy.deepcopy(WORLD['pages']).items()}; self.calls = []; self.issues = {}; self.comments = {}
        self.runs = {r: [] for r in CLOCK}; self.jobs = {}; self.notes = {}; self.logs = {}; self.trees = {}; self.commits = {}
        self.fresh(now)
        for repo in CLOCK: self.hourly(repo)
        self.margin_jobs = {w: [{'id': 900 + i, 'created_at': z(now - dt.timedelta(minutes=20)), 'status': 'completed', 'conclusion': 'success', 'html_url': 'u'}]
                            for i, w in enumerate(('senate.yml', 'house.yml', 'governor.yml'))}
        self.margin_jobs.update({w: [{'id': 950 + i, 'created_at': z(now - dt.timedelta(hours=h)), 'status': 'completed', 'conclusion': 'success', 'html_url': 'u'}]
                                 for i, (w, h) in enumerate((('senate-money.yml', 20), ('senate-after.yml', 30), ('house-after.yml', 30), ('governor-after.yml', 30)))})
        for repo, path, files in (('the-margin', 'docs/archive', {'2026-11-25T1756Z.json': 'a1', '2026-11-26T0102Z.json': 'a2'}), ('the-margin', 'docs/archive/upstream', {'nowcast-x.js.gz': 'u1'}),
                                  ('tipping-point', 'docs/record', {'2026-11-25T175204Z.json': 'r1'}), ('fifty-two-keys', 'archive', {'2026-11-22T185400Z.json': 'k1'})):
            self.trees[(repo, path)] = dict(files)

    # ------------------------------------------------------------------------------------------- files, kept fresh
    def js(self, url):
        s = self.pages[url]; return json.loads(s[s.index('{'):s.rindex('}') + 1])

    def put_js(self, url, obj, var):
        self.pages[url] = f'window.{var} = ' + json.dumps(obj) + ';\n'

    def get(self, url):
        return json.loads(self.pages[url])

    def put(self, url, obj):
        self.pages[url] = json.dumps(obj)

    def fresh(self, now):
        """Every date that should move with the day set to the day of `now` (Eastern). The polls on the issues, which The
        Margin's files have held since December 28, 2026, after these were saved, are put in as they stand there."""
        today = now.astimezone(ET).date(); d = str(today); stamp = z(now - dt.timedelta(minutes=30))
        man = self.get(G + 'the-margin/api/manifest.json'); man['forecast']['as_of'] = d; man['made'] = stamp[:16] + 'Z'
        self.put(G + 'the-margin/api/manifest.json', man); self.put(R + 'the-margin/main/docs/api/manifest.json', man)
        for f in ('forecast', 'senate', 'house', 'governor'):
            x = self.get(G + f'the-margin/api/{f}.json'); x['as_of'] = d; self.put(G + f'the-margin/api/{f}.json', x)
        inp = self.get(R + 'the-margin/main/data/inputs.json'); inp['as_of'] = d
        inp['read'] = {k: (stamp[:16] + 'Z' if k == 'markets' else d) for k in [*inp['read'], 'issues']}; inp['lichtman_wiki']['read'] = d
        self.put(R + 'the-margin/main/data/inputs.json', inp); self.issue_polls(now, 45, 20)
        for job in ('senate-forecast', 'house-forecast', 'governor-forecast', 'senate-money', 'senate-after', 'house-after', 'governor-after'):
            u = G + f'the-margin/api/health/{job}.json'; h = self.get(u); grace = 1 if job.endswith('forecast') else 2 if job == 'senate-money' else 8
            h.update(last_run=d, last_success=d, overdue_after=str(today + dt.timedelta(days=grace)), ok=True, error=None, failing_since=None); self.put(u, h)
        k = self.get(G + self.mm + '/keys.json'); k['date'] = d
        k['horizon']['days_to_close'] = (dt.date(2028, 8, 1) - today).days
        self.put(G + self.mm + '/keys.json', k); self.put(R + self.mm + '/main/docs/keys.json', k)
        u = self.get(R + self.mm + '/main/data/update_log.json'); u['read_on'] = {'economy': d, 'polls': d}; self.put(R + self.mm + '/main/data/update_log.json', u)
        a = self.get(R + self.mm + '/main/data/approval_polls.json'); a['fetched'] = d
        a['polls'][-1]['end'] = str(today - dt.timedelta(days=2)); self.put(R + self.mm + '/main/data/approval_polls.json', a)
        p = self.get(R + self.mm + '/main/data/primaries.json'); p['checked'] = d; self.put(R + self.mm + '/main/data/primaries.json', p)
        L = self.js(G + 'tipping-point/live.js'); L['as_of'] = d; L['generated_at'] = stamp
        self.put_js(G + 'tipping-point/live.js', L, 'LIVE'); self.put_js(R + 'tipping-point/main/docs/live.js', L, 'LIVE')
        N = self.js(G + 'tipping-point/nowcast.js'); N['as_of'] = d; N['generated_at'] = stamp
        N['approval']['state_data']['as_of'] = str(today - dt.timedelta(days=2))
        N['economy']['through'] = f'{(today.replace(day=1) - dt.timedelta(days=40)):%Y-%m}'
        self.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
        w = self.get(G + 'tipping-point/watch.json'); w['looked'] = d; self.put(G + 'tipping-point/watch.json', w)
        self.commits = {r: z(now - dt.timedelta(hours=2)) for r in CLOCK}

    def issue_polls(self, now, *ago, read=0):
        """The polls on the issues that The Margin's forecast holds, by how many days ago each ended (none given: no poll of
        the last year in hand), and how many days ago they were last looked for with success."""
        on = lambda n: str(now.astimezone(ET).date() - dt.timedelta(days=n))
        x = self.get(G + 'the-margin/api/forecast.json')
        x['inputs']['issues'] = {'dem': 54.348, 'trust': 59.016, 'polls': [{'last': on(n), 'pollster': 'Strength In Numbers/Verasight', 'dem': 49, 'rep': 34} for n in ago]} if ago else None
        self.put(G + 'the-margin/api/forecast.json', x)
        inp = self.get(R + 'the-margin/main/data/inputs.json'); inp['read']['issues'] = on(read); self.put(R + 'the-margin/main/data/inputs.json', inp)

    # --------------------------------------------------------------------------------------------- runs, hour by hour
    def hourly(self, repo, hours=30):
        """A clock run every hour for the last `hours` hours, each a good check that found nothing new."""
        self.runs[repo] = []
        base = self.now.replace(minute=CLOCK[repo], second=4, microsecond=0)
        if base > self.now: base -= dt.timedelta(hours=1)
        for h in range(hours):
            self.add_run(repo, base - dt.timedelta(hours=h))

    def advance(self, hours, manual=()):
        """Move the clock on: each site not in `manual` gets its clock runs for the hours passed, and The Margin's hourly
        jobs run after them."""
        old = self.now; self.now = old + dt.timedelta(hours=hours)
        for repo in CLOCK:
            if repo in manual: continue
            x = old.replace(minute=CLOCK[repo], second=4, microsecond=0)
            while x <= self.now:
                if x > old: self.add_run(repo, x)
                x += dt.timedelta(hours=1)
        for w in ('senate.yml', 'house.yml', 'governor.yml'): self.margin_jobs[w][0]['created_at'] = z(self.now - dt.timedelta(minutes=20))
        for w, h in (('senate-money.yml', 10), ('senate-after.yml', 30), ('house-after.yml', 30), ('governor-after.yml', 30)): self.margin_jobs[w][0]['created_at'] = z(self.now - dt.timedelta(hours=h))
        self.commits = {r: z(self.now - dt.timedelta(hours=2)) for r in CLOCK}

    def add_run(self, repo, when, result='nothing new', kind='clock', note=None, step=None):
        rid = int(when.timestamp()) * 10 + len(repo)
        title = {'clock': 'Check: outside clock', 'schedule': 'Check: schedule', 'told': 'Told by another site'}[kind]
        run = {'id': rid, 'created_at': z(when), 'updated_at': z(when + dt.timedelta(minutes=2)), 'run_started_at': z(when), 'status': 'completed',
               'conclusion': 'failure' if result == 'failed' else 'success', 'display_title': title,
               'event': {'clock': 'workflow_dispatch', 'schedule': 'schedule', 'told': 'repository_dispatch'}[kind], 'html_url': f'https://github.com/KA82205/{self.gh(repo)}/actions/runs/{rid}'}
        self.runs[repo] = sorted(self.runs[repo] + [run], key=lambda r: r['created_at'], reverse=True)
        a, b = when + dt.timedelta(seconds=40), when + dt.timedelta(seconds=90)
        upd = {'tipping-point': 'Fetch latest polls and economic data, run the model if anything is new'}.get(repo, 'Read the sources')
        steps = [{'name': 'Tests', 'conclusion': 'failure' if step == 'Tests' else 'success', 'started_at': z(when), 'completed_at': z(a)},
                 {'name': upd, 'conclusion': 'failure' if result == 'failed attempt' and step != 'Tests' else ('skipped' if step == 'Tests' else 'success'), 'started_at': z(a), 'completed_at': z(b)},
                 {'name': "Look for a new publication by the models' authors", 'conclusion': 'success', 'started_at': z(b), 'completed_at': z(b + dt.timedelta(seconds=3))},
                 {'name': 'Save', 'conclusion': 'success' if result == 'saved' else 'skipped', 'started_at': z(b), 'completed_at': z(b)}]
        self.jobs[rid] = [{'id': rid + 1, 'name': 'update', 'steps': steps}]
        self.notes[rid + 1] = [{'annotation_level': 'warning', 'message': NODE}] + ([{'annotation_level': 'warning', 'message': note}] if note else [])
        if result == 'failed attempt' and not note:
            self.notes[rid + 1].append({'annotation_level': 'warning', 'message': 'The run failed this hour; the page shows the last good figures. The next hourly run tries again.'})
        stamp = lambda x: x.strftime('%Y-%m-%dT%H:%M:%S.0000000Z')
        self.logs[rid + 1] = '\n'.join([f'{stamp(when)} WARNING: could not read OHPHCI from FRED (HTTP Error 500); a line from a test, outside the step',
                                        f'{stamp(a)} The state economic indexes are not read from FRED at this hour (Wednesday 01:13 Eastern); the last good read is used.',
                                        f'{stamp(a)} Nothing new since the published Nowcast was made: the models are not run again.',
                                        f'{stamp(b)} Authors\' publications: the authors\' publications were already looked for today'])
        return run

    # ------------------------------------------------------------------------------------------------- GitHub's API
    def gh(self, site):
        return self.mm if site == 'fifty-two-keys' else site

    def api(self, method, path, body):
        self.calls.append((method, path, body))
        p = path.split('?')[0]; q = path.split('?')[1] if '?' in path else ''
        named = {self.gh(s): s for s in CLOCK}                    # the repositories GitHub has, and the site each holds
        m = re.fullmatch(r'/repos/KA82205/([\w-]+)', p)
        if m: return (200, {'name': m.group(1)}) if m.group(1) in named else (404, {'message': 'Not Found'})
        m = re.match(r'/repos/KA82205/([\w-]+)/(.*)', p)
        if m.group(1) not in named: return 404, {'message': f'no repository named {m.group(1)} in this world'}
        repo, rest = named[m.group(1)], m.group(2)
        if rest == 'actions/workflows/update.yml/runs' and 'status=' not in q:
            return 200, {'workflow_runs': self.runs[repo][:40]}
        if re.match(r'actions/workflows/[\w.-]+/runs', rest) and 'status=' in q:
            return 200, {'total_count': 0, 'workflow_runs': []}
        m2 = re.match(r'actions/workflows/([\w.-]+)/runs', rest)
        if m2: return 200, {'workflow_runs': self.margin_jobs.get(m2.group(1), [])}
        m2 = re.match(r'actions/runs/(\d+)/jobs', rest)
        if m2: return 200, {'jobs': self.jobs.get(int(m2.group(1)), [])}
        m2 = re.match(r'check-runs/(\d+)/annotations', rest)
        if m2: return 200, self.notes.get(int(m2.group(1)), [])
        if rest == 'actions/workflows':
            files = {'the-margin': ['update.yml', 'senate.yml', 'house.yml', 'governor.yml', 'senate-money.yml', 'monitor.yml'], 'tipping-point': ['update.yml'], 'fifty-two-keys': ['update.yml']}[repo]
            return 200, {'workflows': [{'name': f, 'path': f'.github/workflows/{f}', 'state': getattr(self, 'states', {}).get((repo, f), 'active'), 'html_url': 'u'} for f in files]}
        if rest == 'deployments':
            return 200, [{'statuses_url': f'https://api.github.com/repos/KA82205/{self.gh(repo)}/deployments/1/statuses', 'created_at': self.commits[repo]}]
        if rest == 'deployments/1/statuses':
            return 200, [{'state': getattr(self, 'deploy_state', {}).get(repo, 'success'), 'created_at': self.commits[repo]}]
        if rest == 'commits':
            return 200, [{'commit': {'committer': {'date': self.commits[repo]}}}]
        m2 = re.match(r'git/trees/main:(.+)', rest)
        if m2: return 200, {'tree': [{'path': f, 'sha': s, 'type': 'blob'} for f, s in self.trees.get((repo, m2.group(1)), {}).items()]}
        if rest == 'issues' and method == 'GET':
            return 200, [{'number': n, 'body': i['body']} for n, i in self.issues.items() if i['state'] == 'open' and 'monitor' in i['labels']]
        if rest == 'issues' and method == 'POST':
            n = len(self.issues) + 1; self.issues[n] = dict(body, state='open'); return 201, {'number': n}
        m2 = re.match(r'issues/(\d+)$', rest)
        if m2 and method == 'PATCH': self.issues[int(m2.group(1))].update(body); return 200, {}
        m2 = re.match(r'issues/(\d+)/comments', rest)
        if m2: self.comments.setdefault(int(m2.group(1)), []).append(body['body']); return 201, {}
        if rest == 'labels' and method == 'GET': return 200, []
        if rest == 'labels': return 201, {}
        if rest.endswith('/dispatches') or rest == 'pages/builds' or rest.endswith('/enable'): return 204, None
        return 404, {'message': f'not in this world: {path}'}


class FakeWeb(Web):
    def __init__(self, world):
        super().__init__(token='x', sleep=lambda s: None, clock=lambda: 0); self.w = world

    def request(self, url, method='GET', body=None, headers=None, follow=True):
        self.calls += 1
        if url.startswith('https://api.github.com'):
            path = url[len('https://api.github.com'):]
            if path.endswith('/logs'):
                jid = int(path.split('/')[-2]); return 200, self.w.logs.get(jid, '').encode(), {}
            status, obj = self.w.api(method, path, body)
            return status, (json.dumps(obj).encode() if obj is not None else b''), {'X-RateLimit-Remaining': '900'}
        u = url.split('?monitor=')[0].split('&monitor=')[0]
        if u in self.w.pages: return 200, self.w.pages[u].encode(), {}
        if 'wikipedia.org' in url or 'primarymodel.com' in url or 'hc-ping' in url:
            return 503, b'not in this world', {}
        return 404, b'Not Found', {}


def go(w, state, issues=True):
    web = FakeWeb(w)
    iss = incidents.Issues(web) if issues else None
    ctx, st, save = monitor.run(web, state, w.now, iss, deadman=True)
    return ctx, st, {d['key']: d for d in st['incidents']}


def later(w, hours, manual=()):
    w.advance(hours, manual)


def main():
    bad = []; check = lambda ok, msg: ok or bad.append(msg)
    T0 = t('2026-12-02T07:00:00Z'); TPM = ('tipping-point',)

    # a healthy hour
    w = World(T0); state = {}
    ctx, st, inc = go(w, state)
    check(st['health'] == 'OK' and not inc, f'a healthy hour: nothing to report, found {list(inc)} {ctx.errors}')
    check(not w.issues and not ctx.errors, 'a healthy hour: nothing notified, every check ran')
    check(any(s['name'].startswith('Approval polls (VoteHub') for s in st['sources']) and st['milestones'], 'the dashboard has sources and milestones')
    check(all(c.get('last_check') for s in st['sites'].values() for c in s['components'] if c['name'] == 'Hourly check'), 'each hourly check has a last good check')
    check(st['sites']['fifty-two-keys']['url'] == G + 'fifty-two-keys/', 'before the rename: the old address')

    # Misery and Momentum's repository renamed: the new name and address are read, and nothing is wrong
    w = World(T0, renamed=True); state = {}
    ctx, st, inc = go(w, state)
    paths = [c[1] for c in w.calls]
    check(st['health'] == 'OK' and not inc and not ctx.errors and not w.issues, f'the renamed repository: nothing to report, found {list(inc)} {ctx.errors}')
    check(any('/repos/KA82205/misery-and-momentum/' in p for p in paths) and not any('/repos/KA82205/fifty-two-keys/' in p for p in paths)
          and st['sites']['fifty-two-keys']['url'] == G + 'misery-and-momentum/', 'the renamed repository: read under its new name and address')
    ctx, st, inc = go(World(T0), {})
    check(not inc and st['sites']['fifty-two-keys']['url'] == G + 'fifty-two-keys/', 'and the old name again when GitHub has no new one')

    # the outside clock stops at all three sites; GitHub's schedule still starts runs
    w = World(T0)
    for repo in CLOCK:
        w.runs[repo] = [r for r in w.runs[repo] if t(r['created_at']) < T0 - dt.timedelta(hours=4)]
        w.add_run(repo, T0 - dt.timedelta(minutes=50), kind='schedule')
    ctx, st, inc = go(w, {})
    check('all/clock' in inc and inc['all/clock']['severity'] == 'ACTION' and not any(k.endswith('/clock') and k != 'all/clock' for k in inc),
          f'the clock stops everywhere: one incident for all three sites, not three ({list(inc)})')
    check(not any(k.endswith('/no-run') for k in inc), 'runs started by the schedule: no site is without a run')
    check(len(w.issues) == 1 and 'cron-job.org' in list(w.issues.values())[0]['body'], 'notified at once, naming cron-job.org')
    # ... at one site only
    w = World(T0); w.runs['tipping-point'] = [r for r in w.runs['tipping-point'] if t(r['created_at']) < T0 - dt.timedelta(hours=4)]
    ctx, st, inc = go(w, {})
    check('tipping-point/clock' in inc and 'tipping-point/no-run' in inc and 'all/clock' not in inc, f'the clock stops at one site: {list(inc)}')

    # a check fails, listed as failed (a test), and is notified only once it lasts
    w = World(T0); state = {}
    w.add_run('tipping-point', T0 - dt.timedelta(minutes=5), result='failed', step='Tests', note='Process completed with exit code 1.')
    ctx, st, inc = go(w, state)
    f = inc.get('tipping-point/run-failed') or {}
    check(f.get('severity') == 'ACTION' and 'test' in f.get('cause', '').lower() and not w.issues, f'a failed test: ACTION on the dashboard, not yet notified: {f.get("summary")} / {w.issues}')
    later(w, 1, TPM); w.add_run('tipping-point', w.now - dt.timedelta(minutes=48), result='failed', step='Tests')
    later(w, 1, TPM); w.add_run('tipping-point', w.now - dt.timedelta(minutes=48), result='failed', step='Tests')
    ctx, st, inc = go(w, state)
    check(len(w.issues) == 1 and '[ACTION] Tipping Point' in w.issues[1]['title'] and '@KA82205' in w.issues[1]['body'] and 'assignees' not in w.issues[1],
          f'still failing two hours on: one issue, for information (a mention, not an assignment) ({[i["title"] for i in w.issues.values()]})')
    for field in ('Site:', 'Component:', 'Severity:', 'Began:', 'Link:', 'Likely cause:', 'Recovery:', 'Still working:', 'Simplest fix:', 'Do you need to do anything?'):
        check(field in w.issues[1]['body'], f'the issue says {field}')
    later(w, 1, TPM); w.add_run('tipping-point', w.now - dt.timedelta(minutes=48), result='failed', step='Tests')
    go(w, state)
    check(len(w.issues) == 1 and not w.comments, 'the same failure an hour later: no second issue, no comment')
    # it passes: closed after two runs without it, with one comment
    later(w, 1, TPM); w.add_run('tipping-point', w.now - dt.timedelta(minutes=48))
    go(w, state)
    check(w.issues[1]['state'] == 'open', 'one good run: not closed yet (a flicker does not open and close it)')
    later(w, 1, TPM); w.add_run('tipping-point', w.now - dt.timedelta(minutes=48))
    ctx, st, inc = go(w, state)
    check(w.issues[1]['state'] == 'closed' and len(w.comments.get(1, [])) == 1 and 'Cleared' in w.comments[1][0], f'two good runs: closed with one comment ({w.comments})')
    check(any(r['key'] == 'tipping-point/run-failed' and r['notified'] for r in st['recovered']), 'the dashboard lists it as recovered')

    # a failure listed as passed (the update step failed), that passes within the hour: never notified
    w = World(T0); state = {}
    w.add_run('fifty-two-keys', T0 - dt.timedelta(minutes=5), result='failed attempt')
    ctx, st, inc = go(w, state)
    check(inc.get('fifty-two-keys/run-failed', {}).get('severity') == 'ACTION' and 'passed' in inc['fifty-two-keys/run-failed']['summary'],
          'a run listed as passed with its update step failed is a failed check')
    later(w, 1, ('fifty-two-keys',)); w.add_run('fifty-two-keys', w.now - dt.timedelta(minutes=38))
    ctx, st, inc = go(w, state)
    check('fifty-two-keys/run-failed' not in inc and not w.issues and any(r['key'] == 'fifty-two-keys/run-failed' and not r['notified'] for r in st['recovered']),
          'it passed the next hour: never notified, listed as recovered')

    # a source fails: The Margin's state polls not read for three days; Fifty-Two Keys' polls for three
    w = World(T0); inp = w.get(R + 'the-margin/main/data/inputs.json'); inp['read']['state_polls'] = '2026-11-29'; w.put(R + 'the-margin/main/data/inputs.json', inp)
    u = w.get(R + 'fifty-two-keys/main/data/update_log.json'); u['read_on']['polls'] = '2026-11-28'; w.put(R + 'fifty-two-keys/main/data/update_log.json', u)
    ctx, st, inc = go(w, {})
    check(inc.get('the-margin/read/state_polls', {}).get('severity') == 'ACTION' and inc.get('fifty-two-keys/read/polls', {}).get('severity') == 'ACTION', f'stale sources: {list(inc)}')
    check(any(s['name'].startswith('State polls') and s['health'] == 'ACTION' for s in st['sources']), 'the dashboard marks the source')
    # comparison-only data two days old: WATCH, not ACTION
    w = World(T0); inp = w.get(R + 'the-margin/main/data/inputs.json'); inp['read']['odds'] = '2026-11-28'; w.put(R + 'the-margin/main/data/inputs.json', inp)
    ctx, st, inc = go(w, {})
    check(inc.get('the-margin/read/odds', {}).get('severity') == 'WATCH', 'comparison-only data three days old: WATCH')

    # what needs nobody is never e-mailed: a market not read for days, a key held for a day (shown on the dashboard only)
    def troubles(w):
        man = w.get(G + 'the-margin/api/manifest.json'); man['markets'] = {'failed': {'Kalshi': 'HTTP 503'}, 'counts': {'Polymarket': 3, 'Kalshi': 0}}
        w.put(G + 'the-margin/api/manifest.json', man); w.put(R + 'the-margin/main/docs/api/manifest.json', man)
        K = w.get(G + 'fifty-two-keys/keys.json'); st_ = K['calls']['B07']['status']
        if st_ != 'held':
            K['calls']['B07'].update(status='held', value=None); K['chances']['B07'] = 0.4; K['count']['held'] = K['count'].get('held', 0) + 1; K['count'][st_] -= 1
        w.put(G + 'fifty-two-keys/keys.json', K); w.put(R + 'fifty-two-keys/main/docs/keys.json', K)
    w = World(T0); state = {}; troubles(w); go(w, state)
    for h in (13, 13, 13, 13):
        later(w, h); w.fresh(w.now); troubles(w); ctx, st, inc = go(w, state)
    check('the-margin/markets/Kalshi' in inc and 'fifty-two-keys/held' in inc and not w.issues,
          f'a market down two days and a held key: on the dashboard, never e-mailed ({[i["title"] for i in w.issues.values()]}; {list(inc)})')
    # a fault of the monitor's own: shown at once, e-mailed only once it has lasted a day
    w = World(T0); state = {}
    K = w.get(G + 'fifty-two-keys/keys.json'); K['calls'] = list(K['calls'].items()); w.put(G + 'fifty-two-keys/keys.json', K)
    ctx, st, inc = go(w, state)
    check(inc.get('monitor/checks', {}).get('severity') == 'WATCH' and not w.issues and len(ctx.errors) == 1, f'a check that could not run: WATCH, not e-mailed ({ctx.errors})')
    later(w, 25); K = w.get(G + 'fifty-two-keys/keys.json'); K['calls'] = list(K['calls']) if isinstance(K['calls'], dict) else K['calls']; w.put(G + 'fifty-two-keys/keys.json', K)
    ctx, st, inc = go(w, state)
    check(inc.get('monitor/checks', {}).get('severity') == 'ACTION' and len(w.issues) == 1, f'still failing a day later: ACTION, e-mailed once ({len(w.issues)})')

    # Civiqs: 28 days WATCH, 35 days ACTION, and the issue says so once
    w = World(T0); state = {}
    N = w.js(G + 'tipping-point/nowcast.js'); N['approval']['state_data']['as_of'] = '2026-11-03'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    ctx, st, inc = go(w, state)
    check(inc.get('tipping-point/civiqs', {}).get('severity') == 'WATCH' and len(w.issues) == 1 and 'Yes' in inc['tipping-point/civiqs']['you'], 'Civiqs at 29 days: WATCH, notified, asks for the upload')
    N['approval']['state_data']['as_of'] = '2026-10-27'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST'); later(w, 1); w.fresh(w.now)
    N = w.js(G + 'tipping-point/nowcast.js'); N['approval']['state_data']['as_of'] = '2026-10-27'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    ctx, st, inc = go(w, state)
    check(inc.get('tipping-point/civiqs', {}).get('severity') == 'ACTION' and len(w.issues) == 1 and any('Worse' in c for c in w.comments.get(1, [])), 'at 36 days: ACTION, the same issue, one comment')
    check(any(m['what'].startswith('Upload a new Civiqs') for m in st['manual']), 'the dashboard lists the upload as a manual action')

    # malformed files
    w = World(T0); w.pages[G + 'fifty-two-keys/keys.json'] = '{"as_of": "December 2, 2026", "keys": 52,'
    ctx, st, inc = go(w, {})
    check(any(k.startswith('fifty-two-keys/') and v['severity'] == 'ACTION' and ('could not be read' in v['summary']) for k, v in inc.items()), f'keys.json cut short: {list(inc)}')
    w = World(T0); N = w.js(G + 'tipping-point/nowcast.js'); N['states'] = N['states'][:50]; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    ctx, st, inc = go(w, {})
    check(inc.get('tipping-point/nowcast-invalid', {}).get('severity') == 'ACTION' and '56' in inc['tipping-point/nowcast-invalid']['summary'], 'the Nowcast short of states')
    w = World(T0); K = w.get(G + 'fifty-two-keys/keys.json'); K['calls'].pop('B07'); w.put(G + 'fifty-two-keys/keys.json', K)
    ctx, st, inc = go(w, {})
    check('fifty-two-keys/invalid' in inc, 'a key missing from keys.json')
    w = World(T0); F = w.get(G + 'the-margin/api/forecast.json'); F['p_rep'] = F['p_rep'] + 0.2; w.put(G + 'the-margin/api/forecast.json', F)
    ctx, st, inc = go(w, {})
    check('the-margin/forecast-invalid' in inc, 'chances of a win, a loss and a tie that do not add up')

    # a job fails under a green parent: the Senate forecast's health file says so; notified only once it lasts
    w = World(T0); state = {}
    H = w.get(G + 'the-margin/api/health/senate-forecast.json'); H.update(ok=False, failing_since='2026-12-02', error='What was read does not look right: 12 races'); w.put(G + 'the-margin/api/health/senate-forecast.json', H)
    ctx, st, inc = go(w, state)
    check(inc.get('the-margin/senate-forecast', {}).get('severity') == 'ACTION' and not w.issues, 'the Senate job failed under a green run: ACTION, not notified yet')
    later(w, 2.5); go(w, state)
    check(len(w.issues) == 1 and 'Senate forecast' in w.issues[1]['title'], 'two and a half hours on: notified')
    # an after-election job saying "not added yet" for weeks: lifecycle, not a stopped job
    w = World(t('2027-01-20T15:00:00Z'))
    H = w.get(G + 'the-margin/api/health/house-after.json'); H.update(ok=False, failing_since='2026-12-28', last_run='2027-01-18', last_success='2026-12-21', overdue_after='2026-12-29',
                                                                error='2026: not added yet: 190 contested districts without a share'); w.put(G + 'the-margin/api/health/house-after.json', H)
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('the-margin/house-after', {}).get('severity') == 'WATCH' and 'the-margin/house-after/overdue' not in inc,
          f'"not added yet" three weeks on: WATCH, and not called overdue while it runs every week ({[k for k in inc if "house" in k]})')
    # overdue: started by the monitor, within its limits
    w = World(T0); state = {}
    H = w.get(G + 'the-margin/api/health/senate-money.json'); H.update(overdue_after='2026-11-30', last_success='2026-11-28'); w.put(G + 'the-margin/api/health/senate-money.json', H)
    ctx, st, inc = go(w, state)
    disp = [c for c in w.calls if c[0] == 'POST' and 'senate-money.yml/dispatches' in c[1]]
    check(inc.get('the-margin/senate-money/overdue', {}).get('severity') == 'ACTION' and len(disp) == 1 and 'started' in inc['the-margin/senate-money/overdue']['recovery'],
          f'an overdue job: ACTION, and the monitor starts it ({len(disp)})')
    later(w, 1); go(w, state)
    check(len([c for c in w.calls if c[0] == 'POST' and 'senate-money.yml/dispatches' in c[1]]) == 1, 'an hour later: not started again (the pause is two hours)')
    for h in (1, 4, 4, 4): later(w, h); go(w, state)
    check(len([c for c in w.calls if c[0] == 'POST' and 'senate-money.yml/dispatches' in c[1]]) == 3, 'no more than three tries in a day')

    # a deployment that did not go through: The Margin is asked to publish again
    w = World(T0); state = {}
    man = w.get(G + 'the-margin/api/manifest.json'); man['made'] = '2026-12-01T22:00Z'; w.put(G + 'the-margin/api/manifest.json', man); w.deploy_state = {'the-margin': 'failure'}
    ctx, st, inc = go(w, state)
    builds = [c for c in w.calls if c[0] == 'POST' and c[1].endswith('pages/builds')]
    check(inc.get('the-margin/behind', {}).get('severity') == 'ACTION' and len(builds) == 1, f'the site behind its repository: ACTION and one new build ({len(builds)})')
    w = World(T0); L = w.js(G + 'tipping-point/live.js'); L['generated_at'] = '2026-12-01T20:00:00Z'; w.put_js(G + 'tipping-point/live.js', L, 'LIVE')
    ctx, st, inc = go(w, {})
    check('tipping-point/behind' in inc and not [c for c in w.calls if c[0] == 'POST' and 'tipping-point' in c[1]], 'Tipping Point behind: reported; the monitor does not reach into its repository')
    w = World(T0); w.pages.pop(G + 'fifty-two-keys/')
    ctx, st, inc = go(w, {})
    check(inc.get('fifty-two-keys/down', {}).get('severity') == 'ACTION', 'a site that does not answer')

    # tokens refused
    w = World(T0); w.add_run('fifty-two-keys', T0 - dt.timedelta(minutes=30), note='The Margin could not be told (HTTP 401); its hourly check will pick the change up.')
    ctx, st, inc = go(w, {})
    f = inc.get('fifty-two-keys/dispatch') or {}
    check(f.get('severity') == 'ACTION' and 'DISPATCH_TOKEN' in f.get('fix', '') and len(w.issues) == 1, f'a message refused with 401: ACTION naming DISPATCH_TOKEN ({f.get("summary")})')
    w = World(T0); H = w.get(G + 'the-margin/api/health/senate-money.json'); H.update(ok=False, failing_since='2026-12-02', error='FEC_API_KEY is not set'); w.put(G + 'the-margin/api/health/senate-money.json', H)
    ctx, st, inc = go(w, {})
    check(inc.get('the-margin/senate-money', {}).get('severity') == 'ACTION' and 'FEC_API_KEY' in inc['the-margin/senate-money']['fix'], 'the FEC key missing: ACTION, says which secret')

    # milestones
    w = World(t('2027-11-13T15:00:00Z')); ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('milestone/desart-freeze', {}).get('severity') == 'ACTION', 'November 13, 2027 without the long-range model fixed: ACTION')
    N = w.js(G + 'tipping-point/nowcast.js'); N['desart_final'] = {'frozen': True}; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    ctx, st, inc = go(w, {}, issues=False)
    check('milestone/desart-freeze' not in inc and any(m['state'] == 'done' and 'long-range' in m['what'] for m in ctx.milestones), 'fixed: the milestone is done')
    w = World(t('2027-01-15T15:00:00Z')); ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('fifty-two-keys/d01', {}).get('severity') == 'WATCH', 'January 15, 2027, D01 not final: WATCH')
    w = World(t('2028-11-03T15:00:00Z')); ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('milestone/official-call', {}).get('severity') == 'ACTION', "November 3, 2028 without Misery and Momentum's official call locked: ACTION")
    w.put(R + 'fifty-two-keys/main/data/official_call_2028.json', {'year': 2028, 'call': 'D', 'made': '2028-11-01T16:12:00Z'})
    ctx, st, inc = go(w, {}, issues=False)
    check('milestone/official-call' not in inc and any(m['state'] == 'done' and 'official 2028 call' in m['what'] for m in ctx.milestones), 'the official call locked: the milestone is done')
    w = World(t('2027-02-02T15:00:00Z')); ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('fifty-two-keys/d01', {}).get('severity') == 'ACTION', 'February 2, 2027, D01 not final: ACTION')
    w = World(T0); W_ = w.get(G + 'tipping-point/watch.json')
    W_['found'] = [{'model': 'the long-range model', 'title': 'A Long-Range State-Level Forecast of the 2028 Presidential Election', 'authors': ['DeSart'], 'published': '2027-11-20',
                    'where': 'PS: Political Science & Politics', 'url': 'https://doi.org/10.1017/x'},
                   {'model': 'the approval-and-economy model', 'title': 'Public opinion in 2028 and beyond', 'authors': ['Enns'], 'published': '2027-03-01', 'where': 'Some Journal', 'url': 'https://doi.org/10.1/y'}]
    w.put(G + 'tipping-point/watch.json', W_)
    ctx, st, inc = go(w, {})
    check(inc.get('tipping-point/authors/desart', {}).get('severity') == 'ACTION' and any(k.startswith('tipping-point/publication/') and v['severity'] == 'WATCH' for k, v in inc.items()),
          f'the authors\' forecast found: ACTION to put it in; another paper: WATCH only ({list(inc)})')
    L = w.js(G + 'tipping-point/live.js'); L['academic']['sources']['desart'] = "authors' forecast"; w.put_js(G + 'tipping-point/live.js', L, 'LIVE')
    ctx, st, inc = go(w, {})
    check('tipping-point/authors/desart' not in inc, 'once put in: cleared')

    # Lichtman's 2028 row on Wikipedia, not shown on The Margin two days on; Norpoth's call on primarymodel.com
    w = World(T0); inp = w.get(R + 'the-margin/main/data/inputs.json')
    inp['lichtman_wiki'] = {'seen': {'row': {'keys': {'1': False}}, 'since': '2026-11-29'}, 'read': '2026-12-02', 'revision': 1, 'shown': None}; w.put(R + 'the-margin/main/data/inputs.json', inp)
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('the-margin/lichtman-not-shown', {}).get('severity') == 'ACTION', "Lichtman's row on Wikipedia for three days and not shown: ACTION")
    w = World(t('2028-01-20T15:00:00Z')); w.pages['https://primarymodel.com/'] = '<html><body><h1>The Primary Model</h1><p>Forecast for 2028: the Republican nominee is 75% certain to win the presidency.</p></body></html>'
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('the-margin/norpoth', {}).get('severity') == 'ACTION' and any('Norpoth' in m['what'] for m in st['manual']), "Norpoth's 2028 call published and not entered: ACTION, and a manual action")
    w.pages[R + 'the-margin/main/misery.py'] = 'PRIMARY_MODEL_NEXT = {2028: True}\n'
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('the-margin/norpoth', {}).get('severity') == 'ACTION', "entered on The Margin only: Fifty-Two Keys' forecast still needs it, so it is still asked for")
    w.pages[R + 'fifty-two-keys/main/economy_rules.py'] = 'PRIMARY_MODEL_NEXT = {2028: False}\n'
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('the-margin/norpoth', {}).get('severity') == 'ACTION', 'the two files say different things: still asked for')
    w.pages[R + 'fifty-two-keys/main/economy_rules.py'] = 'PRIMARY_MODEL_NEXT = {2028: True}\n'
    ctx, st, inc = go(w, {}, issues=False)
    check('the-margin/norpoth' not in inc and any(m['state'] == 'done' and 'Norpoth' in m['what'] for m in ctx.milestones), 'entered in both: done')

    # Tipping Point freezes on purpose (August 6, 2028); The Margin carries on
    F0 = t('2028-08-10T15:00:00Z'); w = World(F0)
    for url, var in ((G + 'tipping-point/live.js', 'LIVE'), (R + 'tipping-point/main/docs/live.js', 'LIVE')):
        L = w.js(url); L['academic'] = {'fixed': True, 'since': '2028-08-06', 'updated': None, 'sources': {'enns': "authors' forecast", 'desart': "authors' forecast"}}; w.put_js(url, L, var)
    N = w.js(G + 'tipping-point/nowcast.js'); N['as_of'] = '2028-08-06'; N['desart_final'] = {'frozen': True}; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    K = w.get(G + 'fifty-two-keys/keys.json'); K['count']['closed'] = True; w.put(G + 'fifty-two-keys/keys.json', K); w.put(R + 'fifty-two-keys/main/docs/keys.json', K)
    ctx, st, inc = go(w, {}, issues=False)
    check('tipping-point/nowcast-date' not in inc and 'milestone/tp-freeze' not in inc and any(m['state'] == 'done' and 'final forecast' in m['what'] for m in ctx.milestones),
          f'the academic forecast fixed on purpose: not a failure ({[k for k in inc if k.startswith("tipping")]})')
    check(not any(k.startswith('the-margin/') and v['severity'] == 'ACTION' for k, v in inc.items()), f'The Margin carries on: {[k for k in inc if k.startswith("the-margin")]}')
    L = w.js(G + 'tipping-point/live.js'); L['as_of'] = '2028-08-07'; w.put_js(G + 'tipping-point/live.js', L, 'LIVE')
    inp = w.get(R + 'the-margin/main/data/inputs.json'); inp['read']['live'] = '2028-08-07'; w.put(R + 'the-margin/main/data/inputs.json', inp)
    ctx, st, inc = go(w, {}, issues=False)
    check(inc.get('tipping-point/live-date', {}).get('severity') == 'ACTION' and 'the-margin/read/live' not in inc,
          f'its live feed stops after the freeze: ACTION, reported once, at Tipping Point ({[k for k in inc]})')

    # the polls on the issues, read by The Margin's forecast from July 31, 2028: one must be recent and they must be being read
    def issue_polls(day, *ago, read=0):
        w = World(t(f'{day}T15:00:00Z')); w.issue_polls(w.now, *ago, read=read); ctx, st, inc = go(w, {}, issues=False)
        return inc.get('the-margin/issue-polls', {}).get('severity'), next(m['state'] for m in ctx.milestones if 'trust on the issues' in m['what'])
    for ago, read, want, why in (((45, 20), 0, None, 'recent polls, read today: nothing'), ((60,), 3, None, 'one 60 days old, read three days ago: nothing yet'),
                                 ((61,), 0, 'WATCH', 'none for 61 days: WATCH'), ((91,), 0, 'ACTION', 'none for 91 days: ACTION'), ((), 0, 'ACTION', 'none in the last year: ACTION'),
                                 ((45, 20), 4, 'WATCH', 'recent polls, not read for four days: WATCH')):
        got = issue_polls('2028-08-10', *ago, read=read)
        check(got == (want, 'watched'), f'polls on the issues in the last hundred days, {why} ({got})')
    for day, state_ in (('2026-12-29', 'upcoming'), ('2028-07-30', 'upcoming'), ('2028-11-08', 'done')):
        got = issue_polls(day, read=30)
        check(got == (None, state_), f'no poll on the issues on {day}, when the forecast does not read them: nothing ({got})')

    # an archived forecast rewritten: reported until restored
    w = World(T0); state = {}
    go(w, state)
    w.trees[('the-margin', 'docs/archive')]['2026-11-25T1756Z.json'] = 'changed'
    ctx, st, inc = go(w, state)
    check(inc.get('the-margin/archive-changed/docs/archive', {}).get('severity') == 'ACTION', 'an archived forecast changed: ACTION')
    later(w, 1); ctx, st, inc = go(w, state)
    check('the-margin/archive-changed/docs/archive' in inc, 'still changed an hour later: still reported')
    w.trees[('the-margin', 'docs/archive')]['2026-11-25T1756Z.json'] = 'a1'; later(w, 1); ctx, st, inc = go(w, state)
    check('the-margin/archive-changed/docs/archive' not in inc, 'restored: cleared')

    # an issue closed by hand: seen; notified again only if it gets worse
    w = World(T0); state = {}
    N = w.js(G + 'tipping-point/nowcast.js'); N['approval']['state_data']['as_of'] = '2026-11-03'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    go(w, state); w.issues[1]['state'] = 'closed'
    later(w, 1); w.fresh(w.now); N = w.js(G + 'tipping-point/nowcast.js'); N['approval']['state_data']['as_of'] = '2026-11-03'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST')
    go(w, state)
    check(len(w.issues) == 1 and not w.comments and state['incidents']['open']['tipping-point/civiqs']['acknowledged'], 'closed by hand: no new issue, no comment')
    N['approval']['state_data']['as_of'] = '2026-10-20'; w.put_js(G + 'tipping-point/nowcast.js', N, 'NOWCAST'); later(w, 1); go(w, state)
    check(len(w.issues) == 2 and '[ACTION]' in w.issues[2]['title'], 'worse than when it was closed: a new issue')

    # the workflow of a site switched off by GitHub
    w = World(T0); w.states = {('the-margin', 'senate.yml'): 'disabled_inactivity'}
    ctx, st, inc = go(w, {})
    check(inc.get('the-margin/disabled/senate.yml', {}).get('severity') == 'ACTION' and any(c[1].endswith('senate.yml/enable') for c in w.calls), 'a workflow switched off for inactivity: switched back on')
    w = World(T0); w.states = {('the-margin', 'senate.yml'): 'disabled_manually'}
    ctx, st, inc = go(w, {})
    check('the-margin/disabled/senate.yml' in inc and not any(c[1].endswith('/enable') for c in w.calls), 'switched off by hand: reported, left off')

    # a large move with a changed input is not an error; one without is looked into
    w = World(T0); idx = w.get(G + 'the-margin/archive/index.json')
    for e in idx: e['made'] = '2026-11-28T12:00Z'
    w.put(G + 'the-margin/archive/index.json', idx)
    state = {'seen': {'margin_p_hist': [[z(T0 - dt.timedelta(hours=24)), 0.30]]}}
    ctx, st, inc = go(w, state, issues=False)
    check('the-margin/large-move' in inc, f'a 30-point move with nothing new in the archive: WATCH ({list(inc)})')
    idx = w.get(G + 'the-margin/archive/index.json'); idx.append({'made': z(T0 - dt.timedelta(hours=2))[:16] + 'Z', 'why': ['national polls'], 'file': 'x.json'}); w.put(G + 'the-margin/archive/index.json', idx)
    man = w.get(G + 'the-margin/api/manifest.json'); man['forecast']['kept'] = len(idx); man['forecast']['last_kept'] = 'x.json'; w.put(G + 'the-margin/api/manifest.json', man)
    state = {'seen': {'margin_p_hist': [[z(T0 - dt.timedelta(hours=24)), 0.30]]}}
    ctx, st, inc = go(w, state, issues=False)
    check('the-margin/large-move' not in inc, 'the same move after new national polls: not an error')

    # how the Nowcast is made: a field the monitor did not record before is not a change; a real change is a WATCH
    from ops import sites
    from ops.base import Ctx
    N = {'summary': {'simulations': 20000}, 'approval': {'basis': 'paper', 'paper_sources': ['YouGov'], 'pooled': True, 'trend_days': 60}}
    c = Ctx(now=T0, web=None, state={'seen': {'tp_method': {'simulations': 20000, 'basis': 'paper', 'sources': ['YouGov']}}})
    sites._tp_method(c, N)
    check(not c.findings and c.seen('tp_method')['pooled'] is True, f'the method fingerprint gains a field: no finding ({[f.key for f in c.findings]})')
    sites._tp_method(c, dict(N, approval=dict(N['approval'], pooled=False, trend_days=30)))
    check([f.key for f in c.findings] == ['tipping-point/method'] and c.findings[0].severity == 'WATCH', 'the approval average stops pooling: WATCH, not a notice')

    # a failed test step: the test's own line, not a warning the tests print on purpose
    from ops import runs as RN
    ts = lambda s: s                                                        # a line of the step's log, as _window gives it
    check(RN.test_failure([ts('The economic figures for the Research tab were not read (RuntimeError: FRED did not answer); the last ones stay.'),
                           ts('ok test_the_record_keeps_the_reasons'), ts('FAIL today: missing /2\\.6%/'), ts('  28 polls of the national race')]) == ['FAIL today: missing /2\\.6%/'],
          'a failed test step is named by its FAIL line')
    check(RN.test_failure([ts('Traceback (most recent call last):'), ts('  File "tests/test_update.py", line 132, in <module>'),
                           ts("    assert v['frozen'] is False"), ts('AssertionError')]) == ['AssertionError'], 'or by the last line of its traceback')
    check(RN.test_failure([ts('ok all')]) == [], 'and by nothing when the log says nothing')

    # Tipping Point's log, read for what it says of each source. A poll feed that cannot be read does not stop the step: its
    # last good copy is used and the log says so, VoteHub's too. A step that does stop is not laid at a source's door.
    class LogOnly:
        def __init__(self, text): self.text = text
        def gh_log(self, path): return self.text
    lines = lambda *said: '\n'.join(f'2026-12-20T05:17:{20 + i:02d}.0000000Z {l}' for i, l in enumerate(said))
    src = lambda text, **kw: RN.tp_sources(LogOnly(text), [{'id': 1, 'name': 'update'}], {
        'Fetch latest polls and economic data, run the model if anything is new': dict({'started_at': '2026-12-20T05:17:10Z', 'completed_at': '2026-12-20T05:17:50Z', 'conclusion': 'success'}, **kw)})
    quiet = src(lines('Nothing new since the published Nowcast was made: the models are not run again.'))
    check(quiet['VoteHub approval polls'] == 'ok' and quiet['PollResults approval polls'] == 'ok' and quiet['PollResults 2028 polls'] == 'ok', f'a quiet hour: every feed read ({quiet})')
    down = src(lines('WARNING: VoteHub approval polls fetch failed (HTTP Error 503: Service Unavailable); using the last good copy (1057 polls)',
                     'WARNING: PollResults fetch failed (cut off: 100 polls read of the 1157 the feed says it holds); using the last good copy (1157 records)',
                     'WARNING: PollResults 2028 polls fetch failed (it holds 100 of the 241 polls in the last good copy)',
                     'WARNING: using the last good copy of the PollResults 2028 polls (241 records)',
                     'WARNING: could not read OHPHCI from FRED (the read was refused: an index of 0.0 in 2026-10); using the last good read, through 2026-10',
                     'Not read this hour: FRED state indexes, PollResults 2028 polls, PollResults approval polls, VoteHub approval polls. The published Nowcast stands; the next run tries again.'))
    check(down['VoteHub approval polls'] == 'failed: HTTP Error 503: Service Unavailable' and down['PollResults approval polls'].startswith('failed: cut off: 100 polls')
          and down['PollResults 2028 polls'].startswith('failed: it holds 100 of the 241') and down['FRED state indexes'].startswith('failed: OHPHCI (the read was refused'),
          f'feeds that were not read are named, each with its reason ({down})')
    stopped = src(lines('ERROR: pipeline/published/desart_2028.json could not be read (JSONDecodeError: Expecting value: line 1 column 1 (char 0)). Nothing was changed: the published Nowcast stands until the file can be read or is removed.'),
                  conclusion='failure')
    check(list(stopped) == ['_'] and 'desart_2028.json could not be read' in stopped['_'], f'a step that stopped is not a source that failed ({stopped})')

    # the monitor started as the workflow starts it: as a script, from the top of the repository
    import subprocess, tempfile
    d = tempfile.mkdtemp(); r = subprocess.run([sys.executable, 'ops/monitor.py', '--state', d, '--gate', 'hand'], capture_output=True, text=True, cwd=ROOT)
    check(r.returncode == 0 and 'a run is due' in r.stdout, f'started as a script: {r.stdout[-200:]} {r.stderr[-400:]}')
    json.dump({'checked_at': z(dt.datetime.now(UTC))}, open(os.path.join(d, 'state.json'), 'w'))
    r = subprocess.run([sys.executable, 'ops/monitor.py', '--state', d, '--gate', 'workflow_run'], capture_output=True, text=True, cwd=ROOT)
    check(r.returncode == 0 and 'too soon' in r.stdout, f'a second run within 40 minutes of the last, after a presidential check: too soon ({r.stdout[-120:]})')

    print('FAIL: ' + '\n  '.join(bad) if bad else 'OK: the monitor (clock, runs, sources, files, jobs, deployments, tokens, milestones, the freeze, the polls on the issues, archives, notifications)')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
