"""The runs on GitHub: whether each site's hourly check is being started (by the outside clock or GitHub's schedule), how
each run ended, whether the public sites were deployed and answer, and whether the sites still tell each other.

A run that GitHub lists as passed can still have failed to read its sources: the sites mark a passing fault as a warning
and only call the run failed three times a day. So each run is read step by step, with its warnings, and sorted into
    saved            it read its sources, found something new and saved it
    nothing new      it read its sources and found nothing new: a good check
    failed attempt   listed as passed, but the step that reads the sources failed (the next run tries again)
    failed           listed as failed
    cancelled        stopped, by a time limit or by a newer run in the queue
"""
import datetime as dt, json, re
from .base import OWNER, SITES, Finding, gh_repo, hours, iso, repo_url, say_age, say_time, site_file, raw, when, ET
from .web import Failed

HIDDEN = re.compile(r'failed this hour|step failed on this run|could not be made this time', re.I)
DISPATCH = re.compile(r'could not be (told|woken)', re.I)
DEPRECATED = re.compile(r'is deprecated|deprecation', re.I)
TIMEOUT = re.compile(r'maximum execution time|timed out|time limit', re.I)
NO_RUN_H = 3                   # ACTION: no run of a site's hourly check in this many hours
NO_CLOCK_H = 3                 # ACTION: no run started by the outside clock in this many hours
STUCK_MIN = 50                 # a run still going after this many minutes
CLASSIFY = 8                   # runs read step by step per workflow and monitor run, newest first (older ones are kept from before)
TP_UPDATE_STEP = re.compile(r'^Fetch latest polls')
TP_WATCH_STEP = re.compile(r'^Look for a new publication')


def kind(run):
    t = run.get('display_title') or ''
    if 'outside clock' in t: return 'clock'
    if 'monitor' in t.lower(): return 'monitor'
    if 'heartbeat' in t: return 'heartbeat'
    if 'Told by another site' in t: return 'told'
    return {'schedule': 'schedule', 'push': 'push', 'workflow_run': 'chain', 'repository_dispatch': 'told'}.get(run.get('event'), 'hand')


KIND_WORDS = {'clock': 'the outside clock', 'monitor': 'the monitor', 'heartbeat': 'a heartbeat from a sister site', 'told': 'a sister site',
              'schedule': "GitHub's schedule", 'push': 'a push', 'chain': 'the run before it', 'hand': 'a person'}


def classify(web, repo, run, log=False):
    """One completed run, step by step: its result, the step that failed, its warnings, and for Tipping Point what each
    source gave (from the run's log)."""
    jobs = web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/actions/runs/{run["id"]}/jobs?per_page=20')['jobs']
    notes, failed_step, saved, deploy, deprecated, steps = [], None, False, None, False, {}
    for j in jobs:
        for s in j.get('steps') or []:
            steps[s.get('name', '')] = s
            if s.get('conclusion') == 'failure' and not failed_step: failed_step = s['name']
            if re.match(r'^Save', s.get('name', '')) and s.get('conclusion') == 'success': saved = True
        if j.get('name') == 'deploy': deploy = j.get('conclusion')
        try:
            ann = web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/check-runs/{j["id"]}/annotations?per_page=50') or []
        except Failed:
            ann = []
        for a in ann:
            msg = (a.get('message') or '').strip()
            if DEPRECATED.search(msg) and 'Node' in msg: deprecated = True; continue
            if msg == 'Process completed with exit code 1.' and failed_step: continue
            notes.append([a.get('annotation_level') or 'notice', msg[:400]])
    c = run.get('conclusion')
    hidden = any(HIDDEN.search(m) for _, m in notes)
    if c == 'failure' or c == 'startup_failure' or c == 'timed_out':
        result = 'failed'
    elif c == 'cancelled':
        result = 'cancelled'
    elif hidden or (failed_step and c == 'success'):
        result = 'failed attempt'
    else:
        result = 'saved' if saved else 'nothing new'
    rec = {'id': run['id'], 'started': run.get('created_at'), 'ended': run.get('updated_at'), 'kind': kind(run), 'conclusion': c,
           'result': result, 'step': failed_step, 'notes': notes[:8], 'deprecated': deprecated, 'deploy': deploy, 'url': run.get('html_url')}
    # A run stopped by a failed test: the test's own words, from the step's log. The step's warnings are no guide here, since
    # tests print the warnings of the failures they act out on purpose.
    if result in ('failed', 'failed attempt') and failed_step and TEST_STEP.search(failed_step):
        job = next((j for j in jobs if any(s.get('name') == failed_step for s in j.get('steps') or [])), None)
        try:
            lines = _window(web.gh_log(f'/repos/{OWNER}/{gh_repo(repo)}/actions/jobs/{job["id"]}/logs').splitlines(), steps[failed_step]) if job else []
        except Failed:
            lines = []
        rec['fail'] = test_failure(lines)
    if log and repo == 'tipping-point':
        try:
            rec['sources'] = tp_sources(web, jobs, steps)
        except Failed as e:
            rec['sources'] = {'_': f'the run log could not be read ({e.status})'}
    return rec


TEST_STEP = re.compile(r'test|^Check the locked model', re.I)


def test_failure(lines):
    """What a failed test step says of its failure: its FAIL lines, or else the last line of the last Python traceback."""
    out = [l.strip() for l in lines if re.match(r'\s*FAIL', l)]
    if not out:
        tb = [i for i, l in enumerate(lines) if l.lstrip().startswith('Traceback (most recent call last)')]
        if tb:
            last = next((l for l in reversed(lines[tb[-1]:]) if re.match(r'\s*[\w.]*(Error|Exception|Exit)\b', l)), None)
            if last: out = [last.strip()]
    return [l[:300] for l in out[:3]]


# ------------------------------------------------------------------------------------- Tipping Point's sources, from its log
def _window(lines, step):
    a, b = when(step.get('started_at')), when(step.get('completed_at'))
    if not a or not b: return []
    out = []
    for l in lines:
        t = when(l[:19] + 'Z') if len(l) > 28 and l[4] == '-' and l[10] == 'T' else None
        if t and a.replace(microsecond=0) <= t.replace(microsecond=0) <= b:
            out.append(l[29:] if len(l) > 29 else '')
    return out


def tp_sources(web, jobs, steps):
    """What Tipping Point's run says of each source: 'ok', 'failed: why', or 'not read' (not due that hour)."""
    job = next((j for j in jobs if j.get('name') == 'update'), None)
    upd = next((s for n, s in steps.items() if TP_UPDATE_STEP.match(n)), None)
    if not job or not upd: return {}
    lines = web.gh_log(f'/repos/{OWNER}/tipping-point/actions/jobs/{job["id"]}/logs').splitlines()
    u = _window(lines, upd); w = _window(lines, next((s for n, s in steps.items() if TP_WATCH_STEP.match(n)), {}))
    text = '\n'.join(u); out = {}
    if upd.get('conclusion') == 'failure' or (u and re.search(r'Traceback|Error:', u[-1] if u else '')):
        # The step stopped. Until December 2026 that meant VoteHub, the one feed whose failure stopped it. Since then a feed
        # that cannot be read is replaced by its last good copy and the log says so (below), so a stopped step is no
        # source's doing: the run is reported as a failed check, and nothing is said of the sources for it.
        last = next((l for l in reversed(u) if re.search(r'Error|Exception|ERROR', l)), 'the step stopped with an error')
        return {'_': f'the update step stopped: {last[:200]}'}
    if not u: return {}
    found = lambda pat: re.search(pat, text)
    m = found(r'WARNING: VoteHub approval polls fetch failed \((.*?)\)')
    out['VoteHub approval polls'] = f'failed: {m.group(1)[:160]}' if m else 'ok'
    m = found(r'WARNING: PollResults fetch failed \((.*?)\)')
    out['PollResults approval polls'] = f'failed: {m.group(1)[:160]}' if m else 'ok'
    m = found(r'WARNING: PollResults 2028 polls fetch failed \((.*?)\)')
    if m: out['PollResults 2028 polls'] = f'failed: {m.group(1)[:160]}'
    elif found(r'last good copy of the PollResults 2028'): out['PollResults 2028 polls'] = 'failed: the last good copy was used'
    else: out['PollResults 2028 polls'] = 'ok'
    if found(r'not read from FRED at this hour'):
        out['FRED state indexes'] = out['Philadelphia Fed state indexes'] = 'not read'
    else:
        m = found(r'WARNING: could not read (\w+) from FRED \((.*?)\)')
        out['FRED state indexes'] = f'failed: {m.group(1)} ({m.group(2)[:100]})' if m else 'ok'
        m = found(r"WARNING: could not read the Philadelphia Fed's file of state indexes \((.*?)\)")
        out['Philadelphia Fed state indexes'] = f'failed: {m.group(1)[:160]}' if m else 'ok'
    m = found(r'WARNING: Could not read the (election article|sitting vice president): (.*)')
    out['Wikipedia (nominees)'] = f'failed: {m.group(2)[:160]}' if m else 'ok'
    wt = '\n'.join(w); cr = "Crossref (authors' publications)"
    m = re.search(r'Crossref was not reached \((.*?)\)', wt)
    if 'already looked for today' in wt: out[cr] = 'not read'
    elif m or 'Crossref was not reached' in wt: out[cr] = 'failed: ' + (m.group(1)[:160] if m else 'no answer')
    elif "Authors' publications:" in wt or 'A new publication' in wt: out[cr] = 'ok'
    return out


# ------------------------------------------------------------------------------------------------- the hourly checks
def main_workflows(ctx):
    """For each site: its hourly check's runs, read and sorted; whether checks are being started, by the clock and by
    GitHub's schedule; whether the latest one worked."""
    cache = ctx.state.setdefault('runs', {}); clock_age = {}
    for repo, S in SITES.items():
        name = S['name']; wf = S['workflow']; link = repo_url(repo, f'/actions/workflows/{wf}')
        try:
            runs = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/actions/workflows/{wf}/runs?per_page=40')['workflow_runs']
        except Failed as e:
            ctx.add(Finding(f'{repo}/runs-unread', 'WATCH', repo, 'Hourly check', f"GitHub's record of runs could not be read ({e.status})",
                            link=link, notify_after=360, cause='GitHub answered with an error; usually passing.'))
            continue
        known = cache.setdefault(repo, {})
        done = [r for r in runs if r.get('status') == 'completed']
        todo = [r for r in done if str(r['id']) not in known][:CLASSIFY]     # the newest first; older ones in the next runs
        for r in todo:
            try:
                known[str(r['id'])] = classify(ctx.web, repo, r, log=True)
            except Failed as e:
                ctx.note(f'{repo}: run {r["id"]} could not be read step by step ({e})')
        recs = [known.get(str(r['id'])) or {'id': r['id'], 'started': r.get('created_at'), 'kind': kind(r), 'conclusion': r.get('conclusion'), 'url': r.get('html_url'), 'notes': [],
                                            'result': {'failure': 'failed', 'cancelled': 'cancelled'}.get(r.get('conclusion'), 'nothing new')} for r in done]
        cache[repo] = {str(r['id']): known[str(r['id'])] for r in done if str(r['id']) in known}      # only runs still listed, only those read
        recs.sort(key=lambda x: x['started'] or '', reverse=True)
        ctx.data.setdefault('runs', {})[repo] = recs
        going = [r for r in runs if r.get('status') in ('queued', 'in_progress', 'waiting', 'pending', 'requested')]
        last_start = max([r.get('created_at') for r in runs] or [None], key=lambda x: x or '')
        clock = next((r for r in runs if kind(r) == 'clock'), None)
        sched = next((r for r in runs if r.get('event') == 'schedule'), None)
        good = next((r for r in recs if r['result'] in ('saved', 'nothing new')), None)
        saved = next((r for r in recs if r['result'] == 'saved'), None)
        real = [r for r in recs if r['result'] != 'cancelled']
        streak = 0
        for r in real:
            if r['result'] in ('failed', 'failed attempt'): streak += 1
            else: break
        clock_age[repo] = ctx.age_h(clock['created_at']) if clock else None
        S_ = SITES[repo]; nxt = _next_clock(ctx.now, S_['clock'])
        row = ctx.comp(repo, 'Hourly check', last_check=good and good['started'], last_retrieval=good and good['started'],
                       last_forecast=saved and saved['started'], next=iso(nxt), next_note=f"the outside clock, at minute {S_['clock']} of each hour",
                       last_run=last_start, last_clock=clock and clock['created_at'], last_schedule=sched and sched['created_at'], link=link,
                       latest=real[0]['result'] if real else None)
        # no run at all for three hours
        age = ctx.age_h(last_start)
        if age is None or age > NO_RUN_H:
            ctx.add(Finding(f'{repo}/no-run', 'ACTION', repo, 'Hourly check', f'No check has started for {say_age(age)}',
                            since=last_start, link=link,
                            cause='Neither the outside clock nor GitHub\'s own schedule has started a run' + (' (the clock has not started one either)' if (clock_age[repo] or 99) > NO_RUN_H else ''),
                            working='The site stays up and shows its last figures.',
                            fix=f'Look at the {name} job at cron-job.org (its history says whether GitHub answered). To check at once: the repository, Actions, the workflow, Run workflow.',
                            you='Yes, if it lasts: the outside clock is the usual reason. The monitor also tries to start a run where it can.'))
        # a run still going long after it should have ended
        for r in going:
            a = ctx.age_h(r.get('run_started_at') or r.get('created_at'))
            if r.get('status') == 'in_progress' and a and a * 60 > STUCK_MIN:
                ctx.add(Finding(f'{repo}/stuck', 'WATCH', repo, 'Hourly check', f'A run has been going for {say_age(a)}', since=r.get('created_at'),
                                link=r.get('html_url'), notify_after=60, cause='A source that does not answer, or a step that hangs. Each run has a time limit and is stopped at it.',
                                working='Runs wait their turn, so nothing else is lost; the time limit ends it.'))
        # the latest run
        if real and real[0]['result'] in ('failed', 'failed attempt'):
            r0 = real[0]; first = real[streak - 1]
            msgs = [m for l, m in r0.get('notes') or [] if l in ('failure', 'warning') and not DISPATCH.search(m)]
            if r0.get('fail'): msgs = ['a test failed: ' + r0['fail'][0]] + r0['fail'][1:] + msgs
            step = r0.get('step') or ''
            cause, fix, you = _failure_cause(repo, step, msgs)
            listed = 'listed as failed' if r0['result'] == 'failed' else ('listed as passed, but its step "' + step + '" failed' if step else 'listed as passed, but its update step failed')
            ctx.add(Finding(f'{repo}/run-failed', 'ACTION', repo, 'Hourly check',
                            f'The latest check failed ({listed})' + (f'; {streak} in a row' if streak > 1 else '') + (f': {msgs[0][:160]}' if msgs else (f' at the step "{step}"' if step else '')),
                            detail='\n'.join(msgs[:5]), since=first['started'], link=r0.get('url'), cause=cause, fix=fix, you=you, notify_after=90,
                            working='The site keeps its last good figures; the next hourly check tries again by itself.',
                            recovery='The next hourly check tries again by itself.'))
        # cross-site messages (Tipping Point and Fifty-Two Keys tell The Margin)
        if repo != 'the-margin':
            day_runs = [r for r in recs if ctx.age_h(r['started']) is not None and ctx.age_h(r['started']) < 24]
            bad = [m for r in day_runs for l, m in r.get('notes') or [] if DISPATCH.search(m)]
            if bad:
                auth = [m for m in bad if re.search(r'\b(401|403|404)\b', m)]
                ctx.add(Finding(f'{repo}/dispatch', 'ACTION' if auth else 'WATCH', repo, 'Telling The Margin',
                                f'{len(bad)} message{"s" if len(bad) > 1 else ""} to The Margin did not go through in the last day' + (f': {auth[0][:120]}' if auth else ''),
                                detail='\n'.join(bad[:5]), link=repo_url(repo, '/actions'), notify_after=0 if auth else 360, notify=bool(auth) or len(bad) >= 3,
                                cause='GitHub refused the DISPATCH_TOKEN (revoked, or its access changed)' if auth else 'GitHub did not answer the message; usually passing.',
                                working='The Margin still finds every change at its own hourly check, so nothing is missed; it is only later.',
                                fix='Make a new fine-grained token for the-margin with Contents: Read and write and save it as DISPATCH_TOKEN in this repository (RUNBOOK.md, Secrets).' if auth else 'Nothing, unless it lasts.',
                                you='Yes: replace the DISPATCH_TOKEN secret (RUNBOOK.md).' if auth else 'Nothing for now.'))
        if any(r.get('deprecated') for r in recs[:5]):
            ctx.data.setdefault('deprecated', []).append(repo)
    # the outside clock: one incident when it is down at all three sites, else one per site
    missing = {k: v for k, v in clock_age.items() if v is None or v > NO_CLOCK_H}
    if len(missing) == len(SITES):
        h = min((v for v in missing.values() if v is not None), default=None)
        ctx.add(Finding('all/clock', 'ACTION', 'all', 'Outside clock', f'The outside clock has not started a check at any of the three sites for {say_age(h)}',
                        since=iso(ctx.now) if h is None else None, link='https://console.cron-job.org/jobs',
                        cause='cron-job.org stopped asking, or GitHub refused its token (cron-job.org e-mails when its jobs fail and switches a job off after 25 failures in a row)',
                        working="GitHub's own schedule still starts runs, late and seldom, and the sites still wake The Margin; nothing is lost, only later.",
                        fix='At cron-job.org, open the three jobs: their history shows the answer GitHub gave. 401: the clock\'s token was refused; make a new one (RUNBOOK.md, The outside clock). A job switched off: switch it on.',
                        you='Yes: look at cron-job.org (RUNBOOK.md, The outside clock).'))
        if h is not None: ctx.findings[-1].since = iso(ctx.now - dt.timedelta(hours=h))
    else:
        for repo, h in missing.items():
            ctx.add(Finding(f'{repo}/clock', 'ACTION', repo, 'Outside clock', f'The outside clock has not started a check here for {say_age(h)}',
                            link='https://console.cron-job.org/jobs',
                            cause=f'The {SITES[repo]["name"]} job at cron-job.org failed or was switched off; the clock still works for the other sites',
                            working="GitHub's own schedule still starts runs here, late and seldom.",
                            fix=f'At cron-job.org, open the {SITES[repo]["name"]} job: its history shows what GitHub answered (RUNBOOK.md, The outside clock).',
                            you='Yes: look at that job at cron-job.org.'))
            if h is not None: ctx.findings[-1].since = iso(ctx.now - dt.timedelta(hours=h))


def _next_clock(now, minute):
    t = now.replace(second=0, microsecond=0)
    return t.replace(minute=minute) if t.minute < minute else t.replace(minute=minute) + dt.timedelta(hours=1)


def _failure_cause(repo, step, msgs):
    m = ' '.join(msgs)
    if re.search(r'test', step or '', re.I) or re.search(r'^Check the locked model', step or ''):
        return ('A test failed before anything was read: the code and the data no longer agree (often a test whose data has since moved on).',
                'Open the run: the failing test names itself. The test or the code needs a fix; nothing is read or published until then.',
                'Yes: the fix is a change to the code. Ask for it in a chat with the run\'s link.')
    if re.search(r'deploy', step or '', re.I):
        return ('GitHub Pages refused the deployment three times (it sometimes asks to try later).', 'Usually nothing: the next hourly check finds the site behind its repository and deploys again.',
                'Nothing unless it lasts.')
    if re.search(r'FRED_API_KEY is not set', m):
        return ('The FRED_API_KEY secret is missing.', 'Save a free FRED key as FRED_API_KEY under Settings, Secrets and variables, Actions.', 'Yes: save the secret.')
    if re.search(r'Stale input', m):
        return ('A source the forecast reads has not been read for too long (the message names it).', 'Usually passes when the source answers again; if it lasts, see RUNBOOK.md, When a run ends as failed.', 'Not unless it lasts more than a day.')
    if re.search(r'held back|Held', m):
        return ('A figure failed its check and its publisher did not confirm it, so it was not used.', 'Usually nothing: it passes once the publisher confirms. To let it in after a look, run the workflow by hand with the series in the trust box.', 'Only if it lasts: RUNBOOK.md, When a run ends as failed.')
    if re.search(r'inbox', m):
        return ('A Civiqs page uploaded to the inbox failed a check and was not used.', 'pipeline/inbox/LAST.md in tipping-point says why; save the page again and upload it again.', 'Yes: upload the Civiqs page again.')
    if re.search(r'does not look right', m):
        return ('The forecast\'s own numbers failed a check before anything was published (output_checks.py).', 'The run\'s log names the numbers; the last good forecast stays. This needs a look at the code or an input it accepted.', 'Yes, if it lasts: ask for a look in a chat with the run\'s link.')
    return ('A source did not answer or answered with something unexpected (the run\'s log says which).', 'Usually nothing: the next hourly check tries again. If it lasts, the run\'s log names the source; RUNBOOK.md says what to do for each.', 'Nothing unless it lasts.')


# ---------------------------------------------------------------------------------------- The Margin's other jobs
MARGIN_JOBS = {      # workflow: (name, how often, hours with no run before it counts as not started)
    'senate.yml': ('Senate forecast', 'after each presidential check', 3),
    'house.yml': ('House forecast', 'after each Senate run', 3),
    'governor.yml': ('Governor forecast', 'after each Senate run', 3),
    'senate-money.yml': ('Senate campaign money', 'daily', 50),
    'senate-after.yml': ('Senate after the election', 'weekly', 8 * 24 + 6),
    'house-after.yml': ('House after the election', 'weekly', 8 * 24 + 6),
    'governor-after.yml': ('Governors after the election', 'weekly', 8 * 24 + 6),
}


def margin_jobs(ctx):
    """When each of The Margin's other jobs last ran and how; a job that has stopped being started is a fault in the chain
    of runs (its health file then goes stale too, a day later)."""
    for wf, (name, often, limit) in MARGIN_JOBS.items():
        try:
            runs = ctx.web.gh(f'/repos/{OWNER}/the-margin/actions/workflows/{wf}/runs?per_page=5')['workflow_runs']
        except Failed as e:
            ctx.note(f'{wf}: runs not read ({e})'); continue
        last = runs[0] if runs else None
        ctx.data.setdefault('jobs', {})[wf] = {'last': last and last.get('created_at'), 'conclusion': last and last.get('conclusion'),
                                               'status': last and last.get('status'), 'url': last and last.get('html_url'), 'name': name, 'often': often}
        age = ctx.age_h(last and last.get('created_at'))
        if (age is None or age > limit) and not (last and last.get('status') in ('queued', 'in_progress')):
            ctx.add(Finding(f'the-margin/{wf[:-4]}/not-started', 'ACTION', 'the-margin', name, f'No run has started for {say_age(age)} (it runs {often})',
                            since=last and last.get('created_at'), link=repo_url('the-margin', f'/actions/workflows/{wf}'), notify_after=60,
                            cause='The run that starts it did not (the chain of runs after each presidential check), and GitHub\'s schedule did not either.',
                            working='The tab keeps its last good figures.', fix='Run the workflow by hand from the Actions tab; the monitor starts it itself where it can.',
                            you='Nothing unless it lasts: the monitor starts it.'))
        done = next((r for r in runs if r.get('status') == 'completed'), None)
        if done and done.get('conclusion') in ('failure', 'startup_failure'):
            ctx.add(Finding(f'the-margin/{wf[:-4]}/run-failed', 'ACTION', 'the-margin', name, 'Its latest run is listed as failed (its health file may not say why)',
                            since=done.get('created_at'), link=done.get('html_url'), notify_after=120,
                            cause='A step outside the forecast itself failed: getting the code, Python, or saving.',
                            working='The tab keeps its last good figures.', fix='Open the run: the failed step says what. Usually passing; the next run tries again.'))


# ------------------------------------------------------------------------------------------- workflows switched off
def workflow_states(ctx):
    for repo in SITES:
        try:
            wfs = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/actions/workflows?per_page=50')['workflows']
        except Failed as e:
            ctx.note(f'{repo}: workflows not read ({e})'); continue
        ctx.data.setdefault('workflows', {})[repo] = wfs
        for w in wfs:
            if w.get('state') != 'active' and not w.get('path', '').endswith(('samples.yml', 'sources.yml')):
                why = 'GitHub switched it off for inactivity (60 days without activity in the repository)' if w['state'] == 'disabled_inactivity' else 'it was switched off by hand' if w['state'] == 'disabled_manually' else w['state']
                ctx.add(Finding(f'{repo}/disabled/{w.get("path", "").split("/")[-1]}', 'ACTION', repo, w.get('name', 'A workflow'), f'The workflow is switched off ({why})',
                                link=w.get('html_url'), cause=why, working='Nothing this workflow does happens until it is switched on.',
                                fix='The repository, Actions, the workflow, Enable workflow.', you='Yes, unless the monitor switches it back on (it does so for The Margin when GitHub switched it off).'))


# ------------------------------------------------------------------------------------------- the public sites
PAGES = {   # what to compare between the site as served and the repository, to tell a deployment that did not go through
    'the-margin': ('api/manifest.json', 'docs/api/manifest.json', lambda d: [d.get('made'), (d.get('forecast') or {}).get('hash')]),
    'tipping-point': ('live.js', 'docs/live.js', lambda d: [d.get('generated_at')]),
    'fifty-two-keys': ('keys.json', 'docs/keys.json', lambda d: [d.get('date'), d.get('as_of'), d.get('engine'), (d.get('likely') or {}).get('index')]),
}


def js_object(text):
    return json.loads(text[text.index('{'):text.rindex('}') + 1])


def pages(ctx):
    """Each site answers, and shows what its repository holds: a deployment that did not go through leaves the site
    behind its own repository."""
    for repo, S in SITES.items():
        name = S['name']
        try:
            status, body = ctx.web.page(S['url'])
        except Failed as e:
            status, body = None, str(e)
        ok = status == 200 and '<title' in body.lower()
        ctx.data.setdefault('up', {})[repo] = ok
        if not ok:
            ctx.add(Finding(f'{repo}/down', 'ACTION', repo, 'Website', f'The site did not answer properly ({status or "no answer"})', link=S['url'], notify_after=30,
                            cause='GitHub Pages is down or the page is missing; githubstatus.com says whether GitHub knows of an outage.',
                            working='The data and the runs are unaffected; they are published again once the site answers.',
                            fix='Usually passes with GitHub. If it lasts with GitHub well, the repository, Settings, Pages says what is wrong.'))
        served, kept, pick = PAGES[repo]
        try:
            a = ctx.web.text(site_file(repo, served)); b = ctx.web.text(raw(repo, kept))
            A = js_object(a) if served.endswith('.js') else json.loads(a)
            B = js_object(b) if kept.endswith('.js') else json.loads(b)
        except (Failed, ValueError) as e:
            ctx.add(Finding(f'{repo}/served-unread', 'ACTION', repo, 'Deployment', f'{served} could not be read from the site or the repository ({e})'[:200],
                            link=site_file(repo, served), notify_after=60, cause='The file is missing, cut short or not valid; or GitHub did not answer.',
                            working='The last copy readers have stays until a good one replaces it.', fix='If it lasts, run the site\'s workflow by hand: it publishes again.'))
            continue
        ctx.data.setdefault('served', {})[repo] = A; ctx.data.setdefault('kept', {})[repo] = B
        deployed = _deployment(ctx, repo)
        behind = pick(A) != pick(B)
        since = None
        if behind:
            try:
                c = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/commits?path={kept}&per_page=1')
                since = c[0]['commit']['committer']['date'] if c else None
            except Failed:
                pass
        lag = ctx.age_h(since) if since else None
        ctx.comp(repo, 'Deployment', last_check=iso(ctx.now), deployed=deployed and deployed.get('at'), state=deployed and deployed.get('state'),
                 behind=bool(behind and lag and lag > 0.5), link=repo_url(repo, '/deployments'), next_note='with each update that saves something new')
        if behind and lag is not None and lag > 0.5:
            ctx.add(Finding(f'{repo}/behind', 'ACTION', repo, 'Deployment', f'The site shows an older {served} than the repository holds (saved {say_age(lag)} ago)',
                            since=since, link=repo_url(repo, '/deployments'), notify_after=60,
                            cause='The last deployment did not go through' + (f' (its state: {deployed.get("state")})' if deployed else ''),
                            working='The data are saved; the site shows the previous version until a deployment goes through.',
                            fix='Usually nothing: the site\'s next hourly check deploys again when it finds the site behind. By hand: run the workflow (Run workflow, check left unticked).',
                            recovery='Each site\'s next hourly check deploys again when it finds itself behind.' if repo != 'the-margin' else ''))


def _deployment(ctx, repo):
    try:
        d = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/deployments?environment=github-pages&per_page=1')
        if not d: return None
        st = ctx.web.gh(d[0]['statuses_url'].replace('https://api.github.com', '') + '?per_page=1') or []
        return {'at': (st[0] if st else d[0]).get('created_at'), 'state': (st[0] if st else {}).get('state') or 'started'}
    except Failed:
        return None


# --------------------------------------------------------------------------------- a repository with no activity
def inactivity(ctx):
    """GitHub switches off the scheduled workflows of a public repository with no activity for 60 days."""
    for repo in SITES:
        try:
            c = ctx.web.gh(f'/repos/{OWNER}/{gh_repo(repo)}/commits?per_page=1')
        except Failed:
            continue
        at = c[0]['commit']['committer']['date'] if c else None
        ctx.data.setdefault('last_commit', {})[repo] = at
        h = ctx.age_h(at)
        if h is not None and h > 45 * 24:
            ctx.add(Finding(f'{repo}/inactive', 'WATCH', repo, 'Repository', f'No commit for {say_age(h)}: GitHub switches off scheduled workflows after 60 days without one',
                            since=at, link=repo_url(repo, '/commits'), cause='The site has found nothing new for weeks, or its runs stopped saving.',
                            fix='Any commit resets the count; the monitor also reports a workflow that is switched off.'))
