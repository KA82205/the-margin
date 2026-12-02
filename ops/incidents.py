"""Incidents and the notifications about them.

A finding that turns up run after run is one incident, known by its key. Nothing here is a task for anyone: the monitor
opens and closes its issues itself. An incident is notified only when it matters to a person: something broken that has
lasted past its own wait and was not put right by itself (ACTION), or a reminder of the few things only a person can do
(the Civiqs page). Everything else, every WATCH that needs nobody, is shown on the dashboard only. A notification is one
GitHub issue in the-margin, which mentions the owner so that GitHub e-mails it and shows it in its app. After that:
    it gets worse (WATCH to ACTION)    one comment
    it gets better (ACTION to WATCH)   one comment
    its details change                 the issue's text is brought up to date, without a notification
    it clears                          one comment saying so, and the issue is closed (after two runs without it, so that
                                       a flicker does not open and close it)
    it comes back within a day         the same issue is reopened, with one comment
An issue closed by hand while the problem lasts counts as seen: it is not notified again unless it gets worse.

Every incident, notified or not, is kept for the dashboard, and cleared ones for thirty days.
"""
import hashlib
from .base import NAMES, OWNER, RANK, hours, iso, say_age, say_time, when
from .web import Failed

LABELS = {'monitor': ('5b6b8c', 'Opened and closed by the monitor (ops/monitor.py)'), 'ACTION': ('c8402f', 'Needs a look'), 'WATCH': ('d4a72c', 'Worth knowing')}
CLEAR_RUNS = 2
REOPEN_H = 24
KEEP_DAYS = 30
DASHBOARD = 'https://ka82205.github.io/the-margin/ops.html'
MARK = '<!-- monitor-key: {} -->'


class Issues:
    """The issues of one repository, through GitHub's API with the workflow's own token (issues: write)."""
    def __init__(self, web, repo='the-margin', dry=False, log=None):
        self.web, self.repo, self.dry, self.log = web, repo, dry, log if log is not None else []
        self.base = f'/repos/{OWNER}/{repo}'; self.labels_ok = False

    def open_keys(self):
        """{incident key: issue number} for the monitor's open issues, or None if they could not be listed."""
        try:
            got = self.web.gh(f'{self.base}/issues?state=open&labels=monitor&per_page=100') or []
        except Failed as e:
            self.log.append(f'issues not listed ({e})'); return None
        out = {}
        for i in got:
            body = i.get('body') or ''
            if '<!-- monitor-key: ' in body:
                out[body.split('<!-- monitor-key: ', 1)[1].split(' -->', 1)[0].strip()] = i['number']
        return out

    def _labels(self):
        if self.labels_ok or self.dry: return
        try:
            have = {l['name'] for l in self.web.gh(f'{self.base}/labels?per_page=100') or []}
            for name, (color, desc) in LABELS.items():
                if name not in have: self.web.gh(f'{self.base}/labels', 'POST', {'name': name, 'color': color, 'description': desc})
            self.labels_ok = True
        except Failed as e:
            self.log.append(f'labels not made ({e})')

    def create(self, title, body, sev):
        self._labels()
        if self.dry: self.log.append(f'would open: {title}'); return -1
        i = self.web.gh(f'{self.base}/issues', 'POST', {'title': title[:250], 'body': body, 'labels': ['monitor', sev]})
        return i['number']

    def comment(self, n, text):
        if self.dry or n is None or n < 0: self.log.append(f'would comment on #{n}: {text[:80]}'); return
        self.web.gh(f'{self.base}/issues/{n}/comments', 'POST', {'body': text})

    def edit(self, n, **fields):
        if self.dry or n is None or n < 0: self.log.append(f'would edit #{n}: {sorted(fields)}'); return
        self.web.gh(f'{self.base}/issues/{n}', 'PATCH', fields)


def title(f):
    site = NAMES.get(f.site, f.site)
    return (f'[{f.severity}] {site}: ' + ('' if f.component == site else f'{f.component}: ') + f.summary)[:200]


def body(f, inc):
    lines = [f.summary, '',
             f'Site: {NAMES.get(f.site, f.site)}', f'Component: {f.component}', f'Severity: {f.severity}',
             f"Began: {say_time(inc.get('since'))}",
             f'Link: {f.link or "none"}', f'Likely cause: {f.cause or "not known"}', f'Recovery: {f.recovery or "none needed or possible by itself"}',
             f'Still working: {f.working or "everything else"}', f'Simplest fix: {f.fix or "see RUNBOOK.md"}', f'Do you need to do anything? {f.you}']
    if f.detail:
        lines += ['', 'Detail:', '```', f.detail[:1500], '```']
    lines += ['', f'For your information, @{OWNER}: the monitor keeps this up to date and closes it itself when it clears; nothing needs doing unless the line above says so. '
                  f'All three sites at a glance: {DASHBOARD}', MARK.format(f.key)]
    return '\n'.join(lines)


def process(ctx, issues=None):
    """Fold this run's findings into the incidents and send what notifications are due. Returns what was done."""
    now = ctx.now; st = ctx.state.setdefault('incidents', {}); opn = st.setdefault('open', {}); rec = st.setdefault('recovered', [])
    done = []
    by_key = {}
    for f in ctx.findings:
        if f.key not in by_key or RANK[f.severity] > RANK[by_key[f.key].severity]: by_key[f.key] = f
    live = issues.open_keys() if issues else None
    for key, f in sorted(by_key.items(), key=lambda kv: -RANK[kv[1].severity]):
        inc = opn.get(key)
        if inc is None:
            back = next((r for r in reversed(rec) if r['key'] == key and r.get('issue') and hours(r['recovered'], now) < REOPEN_H), None)
            inc = opn[key] = {'first_seen': iso(now), 'issue': back['issue'] if back else None, 'reopen': bool(back), 'notified': None, 'acknowledged': False}
        inc.update(severity=f.severity, site=f.site, component=f.component, summary=f.summary, last_seen=iso(now), absent=0, link=f.link,
                   since=f.since or inc.get('since') or inc['first_seen'])
        if live is not None and not inc.get('issue') and key in live:            # the state was lost: the issue says which it is
            inc['issue'], inc['notified'] = live[key], inc.get('notified') or f.severity
        if live is not None and inc.get('issue') and inc.get('notified') and not inc.get('reopen') and key not in live and not inc.get('acknowledged'):
            inc['acknowledged'], inc['ack_severity'] = True, inc['notified']; done.append(f'{key}: closed by hand; counted as seen')
        start = min(when(inc['since']) or now, when(inc['first_seen']))
        due = f.notify and (f.severity == 'ACTION' or f.ask) and (now - start).total_seconds() / 60 >= f.notify_after
        f_body = body(f, inc)
        if not due:
            continue
        try:
            if inc.get('acknowledged'):
                if RANK[f.severity] <= RANK[inc.get('ack_severity') or 'WATCH']:
                    continue
                inc.update(issue=None, acknowledged=False, notified=None)            # worse than when it was closed: a new issue
            if inc.get('issue') is None:
                inc['issue'] = issues.create(title(f), f_body, f.severity) if issues else None
                inc.update(notified=f.severity, notified_at=iso(now), digest=_digest(f_body)); done.append(f'{key}: notified ({f.severity})')
            elif inc.get('reopen'):
                issues and issues.edit(inc['issue'], state='open', title=title(f), body=f_body, labels=['monitor', f.severity])
                issues and issues.comment(inc['issue'], f'It has come back ({say_time(now)}): {f.summary}\n\nDo you need to do anything? {f.you}')
                inc.update(reopen=False, notified=f.severity, notified_at=iso(now), digest=_digest(f_body)); done.append(f'{key}: reopened')
            elif inc.get('notified') != f.severity:
                worse = RANK[f.severity] > RANK[inc.get('notified') or 'WATCH']
                issues and issues.edit(inc['issue'], title=title(f), body=f_body, labels=['monitor', f.severity])
                issues and issues.comment(inc['issue'], f"{'Worse' if worse else 'Better'}: now {f.severity}. {f.summary}\n\nDo you need to do anything? {f.you}")
                inc.update(notified=f.severity, digest=_digest(f_body)); done.append(f'{key}: now {f.severity}')
            elif inc.get('digest') != _digest(f_body):
                issues and issues.edit(inc['issue'], title=title(f), body=f_body)
                inc['digest'] = _digest(f_body)
        except Failed as e:
            ctx.errors.append(f'notification for {key} failed: {e}')
    for key in list(opn):
        if key in by_key: continue
        inc = opn[key]; inc['absent'] = inc.get('absent', 0) + 1
        told = inc.get('issue') is not None and inc.get('notified')
        if told and inc['absent'] < CLEAR_RUNS: continue
        if told and inc['issue'] is not None:
            try:
                if issues:
                    issues.comment(inc['issue'], f"Cleared by {say_time(now)}: {inc.get('summary')} (it began {say_time(inc.get('since'))}, {say_age(hours(inc.get('since'), now))} before). Nothing more to do.")
                    if not inc.get('acknowledged'): issues.edit(inc['issue'], state='closed', state_reason='completed')
                done.append(f'{key}: cleared, issue closed')
            except Failed as e:
                ctx.errors.append(f'closing the issue for {key} failed: {e}'); continue
        rec.append({'key': key, 'severity': inc.get('severity'), 'site': inc.get('site'), 'component': inc.get('component'), 'summary': inc.get('summary'),
                    'since': inc.get('since'), 'first_seen': inc.get('first_seen'), 'recovered': iso(now), 'issue': inc.get('issue'), 'notified': bool(told)})
        del opn[key]
    st['recovered'] = [r for r in rec if hours(r['recovered'], now) < KEEP_DAYS * 24][-200:]
    return done


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]
