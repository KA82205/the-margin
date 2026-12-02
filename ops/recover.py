"""What the monitor puts right by itself. Its token reaches The Margin's repository only, so only The Margin's jobs are
started here; Tipping Point and Fifty-Two Keys recover in their own runs (each deploys again when it finds its site behind,
and each hourly check retries what failed in the last).

    a job that has stopped being started           it is started (the job itself reads, checks and saves as always)
    the hourly presidential check not started      it is started as a check: it stops if nothing is new
    the site behind its repository                 GitHub Pages is asked to publish again
    a workflow GitHub switched off for inactivity  it is switched back on (never one switched off by hand)

Each at most three times in a day, the second try two hours after the first and the third four hours after that, and
never while the same job is running or queued. Nothing here touches a forecast, its method or its data.
"""
from .base import OWNER, hours, iso, say_time
from .web import Failed

REPO = 'the-margin'
JOB_WF = {'senate-forecast': 'senate.yml', 'house-forecast': 'house.yml', 'governor-forecast': 'governor.yml', 'senate-money': 'senate-money.yml',
          'senate-after': 'senate-after.yml', 'house-after': 'house-after.yml', 'governor-after': 'governor-after.yml'}
TRIES, GAPS = 3, (2, 4)            # tries a day; hours between the first and second, the second and third


def allowed(state, key, now):
    tries = [t for t in (state.setdefault('recovery', {}).get(key) or []) if hours(t, now) < 24]
    state['recovery'][key] = tries
    if len(tries) >= TRIES: return False
    return not tries or hours(tries[-1], now) >= GAPS[len(tries) - 1]


def _busy(web, wf):
    n = 0
    for s in ('queued', 'in_progress'):
        try:
            n += web.gh(f'/repos/{OWNER}/{REPO}/actions/workflows/{wf}/runs?status={s}&per_page=1').get('total_count', 0)
        except Failed:
            return True
    return n > 0


def act(ctx, dry=False):
    done = []
    for f in ctx.findings:
        k = f.key; plan = None
        if k == f'{REPO}/no-run':
            plan = ('dispatch', 'update.yml', {'check': 'true', 'source': 'monitor'}, 'started the hourly presidential check')
        elif k.startswith(f'{REPO}/') and k.endswith('/not-started'):
            plan = ('dispatch', k.split('/')[1] + '.yml', None, 'started the job')
        elif k.startswith(f'{REPO}/') and k.endswith('/overdue') and k.split('/')[1] in JOB_WF:
            plan = ('dispatch', JOB_WF[k.split('/')[1]], None, 'started the job')
        elif k == f'{REPO}/behind':
            plan = ('pages', None, None, 'asked GitHub Pages to publish the site again')
        elif k.startswith(f'{REPO}/disabled/') and 'inactivity' in f.summary:
            plan = ('enable', k.split('/')[-1], None, 'switched the workflow back on')
        elif k.startswith(('tipping-point/', 'fifty-two-keys/')) and k.endswith(('/no-run', '/behind', '/disabled')):
            f.recovery = f.recovery or "The monitor cannot start runs in this repository; the site's own next run, the outside clock and GitHub's schedule are its ways back."
            continue
        if not plan: continue
        what, wf, inputs, words = plan
        if not allowed(ctx.state, k, ctx.now):
            n = len(ctx.state['recovery'].get(k) or [])
            f.recovery = f'The monitor has {words} {n} time{"s" if n != 1 else ""} in the last day; it tries again after a pause (at most three times a day).'
            continue
        if what == 'dispatch' and _busy(ctx.web, wf):
            f.recovery = 'A run is already going or waiting; the monitor leaves it be.'; continue
        try:
            if dry:
                ctx.note(f'would have {words} ({wf or ""})')
            elif what == 'dispatch':
                ctx.web.gh(f'/repos/{OWNER}/{REPO}/actions/workflows/{wf}/dispatches', 'POST', {'ref': 'main', **({'inputs': inputs} if inputs else {})}, ok=(200, 204))
            elif what == 'pages':
                ctx.web.gh(f'/repos/{OWNER}/{REPO}/pages/builds', 'POST', None, ok=(200, 201))
            elif what == 'enable':
                ctx.web.gh(f'/repos/{OWNER}/{REPO}/actions/workflows/{wf}/enable', 'PUT', None, ok=(200, 204))
            ctx.state['recovery'].setdefault(k, []).append(iso(ctx.now))
            n = len(ctx.state['recovery'][k])
            f.recovery = f'The monitor {words} at {say_time(ctx.now)} (try {n} of {TRIES} today).'
            done.append(f'{k}: {words}')
        except Failed as e:
            f.recovery = f'The monitor tried and GitHub refused ({e.status}): {e.why[:100]}'
            ctx.errors.append(f'recovery for {k} failed: {e}')
    return done
