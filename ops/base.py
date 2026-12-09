"""What every check shares: the three sites, the clock in Eastern time, and the shape of a finding.

A finding is one thing that needs a look. ACTION: something is broken or overdue and the sites are, or soon will be, worse
for it. WATCH: worth knowing, nothing broken yet. A check that finds nothing wrong adds no finding; it records the
component's state and the freshness of its sources for the dashboard.
"""
import datetime as dt
from dataclasses import dataclass, field, asdict
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')
UTC = dt.timezone.utc
OWNER = 'KA82205'
RANK = {'OK': 0, 'WATCH': 1, 'ACTION': 2}

SITES = {
    'the-margin': {'name': 'The Margin', 'url': 'https://ka82205.github.io/the-margin/', 'workflow': 'update.yml', 'clock': 42,
                   'title': 'The Margin'},
    'tipping-point': {'name': 'Tipping Point', 'url': 'https://ka82205.github.io/tipping-point/', 'workflow': 'update.yml', 'clock': 12,
                      'title': 'Tipping Point'},
    'fifty-two-keys': {'name': 'Misery and Momentum', 'url': 'https://ka82205.github.io/misery-and-momentum/', 'repo': 'misery-and-momentum', 'workflow': 'update.yml', 'clock': 22,
                       'title': 'Misery and Momentum'},
}
NAMES = dict({k: v['name'] for k, v in SITES.items()}, all='All three sites', monitor='The monitor')
# Misery and Momentum's repository was renamed from fifty-two-keys to misery-and-momentum on December 9, 2026, which moved its
# site to ka82205.github.io/misery-and-momentum/. The site keeps the key 'fifty-two-keys' everywhere: in findings, in the
# monitor's state and in what the sites send each other. settle() checks the name GitHub knows at the start of each pass.
MOVES = {'fifty-two-keys': 'misery-and-momentum'}


def gh_repo(site):
    """The GitHub repository a site lives in now."""
    return SITES.get(site, {}).get('repo', site)


def settle(web):
    """Each site whose repository is renamed: the new name and address once GitHub answers for the new name, the old ones
    while it says there is none (404). If GitHub does not answer, the last pass's stand."""
    from .web import Failed
    for site, new in MOVES.items():
        try:
            moved = (web.gh(f'/repos/{OWNER}/{new}') or {}).get('name') == new
        except Failed as e:
            if e.status != 404: continue
            moved = False
        name = new if moved else site
        SITES[site].update(repo=name, url=f'https://ka82205.github.io/{name}/')


def repo_url(repo, rest=''):
    return f'https://github.com/{OWNER}/{gh_repo(repo)}' + rest


def raw(repo, path, ref='main'):
    return f'https://raw.githubusercontent.com/{OWNER}/{gh_repo(repo)}/{ref}/{path}'


def site_file(repo, path):
    return SITES[repo]['url'] + path


# ------------------------------------------------------------------------------------------------------------ time
def when(x):
    """A time from any of the forms the sites write: 2026-12-02T06:11:44Z, 2026-12-02T0613Z, 2026-12-02T06:13Z, or a bare day
    (taken as noon Eastern). None for None or anything else."""
    if x is None: return None
    if isinstance(x, dt.datetime): return x if x.tzinfo else x.replace(tzinfo=UTC)
    if isinstance(x, dt.date): return dt.datetime.combine(x, dt.time(12), ET).astimezone(UTC)
    s = str(x).strip()
    try:
        if len(s) == 10: return dt.datetime.combine(dt.date.fromisoformat(s), dt.time(12), ET).astimezone(UTC)
        if len(s) == 16 and s[10] == 'T' and s.endswith('Z') and ':' not in s[11:]:      # 2026-12-02T0613Z
            s = s[:13] + ':' + s[13:15] + 'Z'
        t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=UTC)
    except ValueError:
        return None


def day(x):
    """The Eastern date of a time, or a date from 'YYYY-MM-DD'."""
    if x is None: return None
    if isinstance(x, dt.date) and not isinstance(x, dt.datetime): return x
    if isinstance(x, str) and len(x.strip()) == 10:
        try: return dt.date.fromisoformat(x.strip())
        except ValueError: return None
    t = when(x)
    return t.astimezone(ET).date() if t else None


def iso(t):
    return t.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ') if t else None


def say_time(t):
    """'Dec 2, 2026, 3:05 AM ET'"""
    t = when(t)
    if not t: return 'unknown'
    e = t.astimezone(ET)
    return f"{e:%b} {e.day}, {e.year}, {e.strftime('%I:%M %p').lstrip('0')} ET"


def say_day(d):
    d = day(d)
    return f'{d:%b} {d.day}, {d.year}' if d else 'unknown'


def hours(a, b):
    return (when(b) - when(a)).total_seconds() / 3600


def say_age(h):
    if h is None: return 'never'
    if h < 1.5: return f'{max(0, round(h * 60))} minutes'
    if h < 48: return f'{round(h)} hours'
    return f'{round(h / 24)} days'


def months_between(a, b):
    """Whole months from month a to month b, each 'YYYY-MM' or a date."""
    ya, ma = (int(str(a)[:4]), int(str(a)[5:7]))
    yb, mb = (int(str(b)[:4]), int(str(b)[5:7]))
    return (yb - ya) * 12 + (mb - ma)


# --------------------------------------------------------------------------------------------------------- findings
@dataclass
class Finding:
    key: str                        # stable across runs: the same problem keeps the same key
    severity: str                   # ACTION or WATCH
    site: str                       # a key of SITES, 'all' or 'monitor'
    component: str
    summary: str                    # the exact failure, in a line
    detail: str = ''
    since: str = None               # when it began, from the evidence (ISO time or day); else when the monitor first saw it
    link: str = None
    cause: str = ''
    working: str = ''
    fix: str = ''
    you: str = 'Nothing for now. The monitor keeps watching and says when it clears.'
    notify_after: int = 0           # minutes from `since` (or first seen) before a notification goes out
    notify: bool = True             # False: shown on the dashboard only
    ask: bool = False               # a reminder of something only a person can do: notified even as WATCH
    recovery: str = ''

    def as_dict(self):
        return asdict(self)


@dataclass
class Ctx:
    """One monitor run: the time, the reader, the state carried from the last run, and what this run found."""
    now: dt.datetime
    web: object
    state: dict
    findings: list = field(default_factory=list)
    components: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    milestones: list = field(default_factory=list)
    manual: list = field(default_factory=list)
    log: list = field(default_factory=list)
    data: dict = field(default_factory=dict)          # what one check read, for another to use
    errors: list = field(default_factory=list)

    @property
    def today(self):
        return self.now.astimezone(ET).date()

    def add(self, f):
        self.findings.append(f); return f

    def comp(self, site, name, **row):
        r = {'site': site, 'name': name, 'health': 'OK'}; r.update(row); self.components.append(r); return r

    def source(self, site, name, **row):
        r = {'site': site, 'name': name, 'health': 'OK'}; r.update(row); self.sources.append(r); return r

    def note(self, msg):
        self.log.append(msg)

    def seen(self, key, default=None):
        return self.state.setdefault('seen', {}).get(key, default)

    def remember(self, key, value):
        self.state.setdefault('seen', {})[key] = value

    def age_h(self, t):
        t = when(t)
        return None if t is None else (self.now - t).total_seconds() / 3600

    def days_old(self, d):
        d = day(d)
        return None if d is None else (self.today - d).days
