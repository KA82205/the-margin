"""Issues and leaders, after Andreas Graefe's model: which side would better handle the issues people care about, and which
candidate is the stronger leader.

Three parts. The forecast reads only the third, and only over the last hundred days; the first two are the Research tab's.

1. The record (research.py's study 12). Graefe's own scores and forecasts (data/issues/scores.csv and published.csv,
   from his papers of 2016 and 2025), and Gallup's question since 1945, "Which political party do you think can do a
   better job of handling the problem you think is most important?" (data/issues/gallup.csv), read at any distance from
   an election by in_hand().

2. The estimate of 2028 (build), made again each day until Election Day. Each day update.py looks for new polls
   (refresh): the monthly Strength In Numbers/Verasight poll, which asks American adults the same question about
   their own top problem, and Gallup's yearly reading. The estimate is then worked out in three steps.

   - The issues: the Republicans' share of those who named either party, averaged over the polls that ended in the last
     90 days (or the last poll before that, up to a year old).
   - If the vote were held now: Graefe's equation for the day before an election, fitted to 1972-2020,
         share of the party in power = 10.844 + 0.465 x issues + 0.315 x leaders.
     Until there are two nominees and polls of who is the stronger leader, leaders is 50, neither side ahead: in his
     table the party in power averaged 49.3 in the elections without a sitting president, as 2028 is.
   - The estimate: it starts from the average result of the party in power in the elections without a sitting
     president and moves to that figure in a straight line over the last 300 days, from none of the way to all of it.
     Two things point to 300: Graefe's weight for the issues falls from 0.465 on the last day to 0.307 a hundred days
     out, a line that reaches zero 290 days out; and in Gallup's record the question says nothing about the result
     that far out (research.py checks both).

   The range is the spread of those elections' results around their average. It narrows only when both halves are
   measured, over the last 100 days, to what the model's own last forecasts have missed by.

3. What the forecast reads (reading, and past for the back-test): the issues alone, from the same polls, through the same
   equation with the leaders even, as if the vote were held that day. It takes a growing part of what the structural models
   count for: nothing 100 days out, half on the last day (model.issues_share). The leaders are left out because they did
   not help: who is seen as the stronger leader misses with the polls of the race, and the issues do not (issues_test.py).

Polls of the two nominees as leaders (data/issues/leaders.csv) are read from the monthly poll if it asks, once the
nominees are known, or added by hand (RUNBOOK.md).

    python issues.py                 the estimate as the polls in hand give it
    python issues.py --text <pdf>    the text of a report, as the reader sees it
"""
import csv, datetime, html, json, os, re, subprocess, sys, tempfile, urllib.request

ROOT = 'data/issues'
OUT = 'data/issues.json'
HISTORY = 'data/issues/estimates.csv'
PAGE = 'https://www.gelliottmorris.com/p/poll'
REPORT = 'https://www.gelliottmorris.com/api/v1/file/{}.pdf'
GALLUP = 'https://news.gallup.com/poll/1675/most-important-problem.aspx'
UA = 'Mozilla/5.0 (compatible; the-margin/1.0; +https://github.com/KA82205/the-margin)'

YEAR, ELECTION, PARTY = 2028, datetime.date(2028, 11, 7), 'R'      # the party in power
EVE = (10.844, 0.465, 0.315)         # Graefe 2025, table 2: the day before an election (constant, issues, leaders)
HUNDRED = (24.615, 0.307, 0.235)     # and a hundred days before
EXPLAINED = (0.965, 0.335)           # the share of the difference between elections the two explain, at each
EVEN = 50.0                          # leaders, while there is no poll of two nominees
FADE, RECENT, OLD, NARROW = 300, 90, 365, 100
SPREAD = 1.415                       # eight in ten results fall this many standard errors from the average of eight (Student's t, 7 degrees of freedom)
EVE_HALF = 1.6                       # and this many points from the model's last forecasts, by its nine misses since 1992 (research.py checks it)
OPEN = {1952: 'D', 1960: 'R', 1968: 'D', 1988: 'R', 2000: 'D', 2008: 'R', 2016: 'D', 2024: 'D'}      # elections since 1952 without a sitting president, and the party in power
NEW_REPORTS = 4                      # the most reports read in a day
MONTHS = {m: i + 1 for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}


# ------------------------------------------------------------------------------------------------ reading the polls
def fetch(url, tries=2, limit=25_000_000):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=60) as r: return r.read(limit)
        except Exception:                            # noqa: BLE001  a second try before giving up
            if attempt == tries - 1: raise


def pdf_text(data):
    """A report's text. Read by a program of its own with a time limit, so that a file it cannot cope with costs a
    reading and never the run."""
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(data); f.flush()
        r = subprocess.run([sys.executable, os.path.abspath(__file__), '--text', f.name], capture_output=True, text=True, timeout=90)
    if r.returncode: raise ValueError('the report could not be read: ' + (r.stderr.strip().split('\n') or [''])[-1][:160])
    return r.stdout


def links(page):
    """The reports the poll's page lists, newest first."""
    return list(dict.fromkeys(re.findall(r'/api/v1/file/([0-9a-f-]{36})\.pdf', page)))


def span(text):
    """The first and last day of the interviews: 'from November 11-13, 2026', 'from June 29 to July 3, 2026'."""
    m = re.search(r'\bfrom ([A-Z][a-z]{2,8})\.? (\d{1,2})(?:, (\d{4}))? ?(?:-|–|—|to|through) ?(?:([A-Z][a-z]{2,8})\.? )?(\d{1,2}),? (\d{4})', text)
    if not m: raise ValueError('no dates of interviews')
    a, b = MONTHS[m[1][:3].lower()], MONTHS[(m[4] or m[1])[:3].lower()]; y = int(m[6])
    first, last = datetime.date(int(m[3]) if m[3] else y - (a > b), a, int(m[2])), datetime.date(y, b, int(m[5]))
    if not 0 <= (last - first).days <= 31: raise ValueError(f'the dates do not look right: {first} to {last}')
    return first, last


def report(text, names=None):
    """What a monthly report says: when, how many people, and, where it asks, which party would do better on the
    respondent's own most important problem (dem, rep and neither, in percent; None where it does not ask). With names,
    the two nominees' (Democrat, Republican), also who is the stronger leader, where it asks that."""
    t = re.sub(r'\s+', ' ', text); first, last = span(t)
    n = re.search(r'sample consists of ([\d,]+)', t)
    out = {'first': first, 'last': last, 'n': int(n[1].replace(',', '')) if n else None, 'dem': None, 'rep': None, 'neither': None, 'leaders': None}
    q = re.search(r'Which (?:political )?party\b[^?]{0,60}\bbetter job\b[^?]{0,160}(?:most important|respondent|ChoiceGroup|top (?:issue|problem))[^?]{0,80}\?(.{0,420})', t)
    if q:
        got = [re.search(p + r'\D{0,3} (\d{1,2})\b', q[1]) for p in ('Democratic Party', 'Republican Party', r'Don.t know(?:/not sure)?')]
        if not all(got): raise ValueError('the question on the most important problem is there and its answers are not')
        d, r, k = (int(g[1]) for g in got)
        if not (15 <= d <= 75 and 15 <= r <= 75 and 96 <= d + r + k <= 104): raise ValueError(f'the answers do not look right: {d}, {r}, {k}')
        out.update(dem=d, rep=r, neither=k)
    if names:
        for q in re.finditer(r'[^?.]{0,200}\b(?:better|stronger|strong) leader\b[^?]{0,200}\?(.{0,420})', t, re.I):
            got = [re.search(re.escape(who.split()[-1]) + r'\b[^\d?]{0,40}(\d{1,2})\b', q[1]) for who in names]
            if all(got) and all(10 <= int(g[1]) <= 85 for g in got) and sum(int(g[1]) for g in got) <= 101:
                out['leaders'] = tuple(int(g[1]) for g in got); break
    return out


def gallup_table(page):
    """Gallup's trend: (its own label, the last day, the Republican Party, the Democratic Party) for each reading."""
    clean = lambda x: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()
    out = []
    for t in re.findall(r'<table.*?</table>', page, re.S):
        rows = [[clean(c) for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)] for r in re.findall(r'<tr.*?</tr>', t, re.S)]
        if not rows or 'Republican Party' not in rows[0] or 'Democratic Party' not in rows[0]: continue
        i, j = rows[0].index('Republican Party'), rows[0].index('Democratic Party')
        for r in rows[1:]:
            m = re.match(r'(\d{4}) ([A-Z][a-z]{2})[a-z]*\.? ?(\d{1,2})?(?: ?[-–—] ?(?:([A-Z][a-z]{2})[a-z]*\.? )?(\d{1,2}))?$', r[0]) if len(r) > max(i, j) else None
            if m and r[i].isdigit() and r[j].isdigit():                  # where only the month is given, its middle
                out.append((r[0], datetime.date(int(m[1]), MONTHS[(m[4] or m[2]).lower()], int(m[5] or m[3] or 15)), int(r[i]), int(r[j])))
        break
    if len(out) < 150: raise ValueError(f"Gallup's table is not in the shape expected ({len(out)} readings)")
    return sorted(set(out), key=lambda x: (x[1], x[0]))


# ------------------------------------------------------------------------------------------------ what is held
def table(name, root=ROOT):
    path = os.path.join(root, name)
    return list(csv.DictReader(open(path, newline='', encoding='utf-8'))) if os.path.exists(path) else []


def save(name, rows, fields, root=ROOT):
    path = os.path.join(root, name); tmp = path + '.tmp'
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    os.replace(tmp, path)


MONTHLY_FIELDS = ['id', 'first', 'last', 'n', 'dem', 'rep', 'neither']
GALLUP_FIELDS = ['label', 'last', 'rep', 'dem']
LEADER_FIELDS = ['last', 'pollster', 'dem', 'rep', 'source']


def refresh(today, names=None, root=ROOT, get=None, text=pdf_text):
    """Look for new polls and add them to what is held: what is new, and what could not be read. One source that fails
    leaves the other alone, and a report that cannot be read is tried again the next day."""
    get = get or fetch; today = datetime.date.fromisoformat(str(today)[:10]); news, failed = [], []
    late = lambda last: not today - datetime.timedelta(days=1200) <= last <= today
    try:
        held = table('monthly.csv', root); known = {r['id'] for r in held}
        ids = links(get(PAGE).decode('utf-8', 'replace'))
        if not ids: raise ValueError('the page lists no reports')
        for i in [i for i in ids if i not in known][:NEW_REPORTS]:
            try:
                r = report(text(get(REPORT.format(i))), names)
                if late(r['last']): raise ValueError(f"the interviews ended {r['last']}")
            except Exception as e:                   # noqa: BLE001  the other reports go on
                failed.append(f'a monthly report ({i[:8]}: {type(e).__name__}: {str(e)[:120]})'); continue
            held.append({k: '' if v is None else v for k, v in {'id': i, **{k: r[k] for k in MONTHLY_FIELDS[1:]}}.items()})
            save('monthly.csv', sorted(held, key=lambda x: str(x['last'])), MONTHLY_FIELDS, root)
            news.append(f"the poll of {r['last']}: " + ('it does not ask which party would do better' if r['dem'] is None else f"Democrats {r['dem']}, Republicans {r['rep']}"))
            if r['leaders']:
                save('leaders.csv', table('leaders.csv', root) + [dict(zip(LEADER_FIELDS, (r['last'], 'Strength In Numbers/Verasight', *r['leaders'], REPORT.format(i))))], LEADER_FIELDS, root)
                news.append(f"the stronger leader: {names[0]} {r['leaders'][0]}, {names[1]} {r['leaders'][1]}")
    except Exception as e:                           # noqa: BLE001  Gallup is still read
        failed.append(f'the monthly poll ({type(e).__name__}: {str(e)[:120]})')
    try:
        held = table('gallup.csv', root); known = {r['last'] for r in held}
        for label, last, rep, dem in gallup_table(get(GALLUP).decode('utf-8', 'replace')):
            if str(last) > max(known) and not late(last):
                held.append(dict(zip(GALLUP_FIELDS, (label, last, rep, dem)))); save('gallup.csv', held, GALLUP_FIELDS, root)
                news.append(f'Gallup, {label}: Democrats {dem}, Republicans {rep}')
    except Exception as e:                           # noqa: BLE001  the readings held stay
        failed.append(f'Gallup ({type(e).__name__}: {str(e)[:120]})')
    return news, failed


# ------------------------------------------------------------------------------------------------ the reading in hand
def two_party(dem, rep, party):
    """The party's share of those who named either one."""
    return 100 * (rep if party == 'R' else dem) / (dem + rep)


def in_hand(polls, day, party):
    """The polls that count on a day: those that ended in the last 90 days, or else the last one before that, up to a
    year old; and their average share for the party. polls: (last day, dem, rep, ...), any order."""
    old = [p for p in polls if day - datetime.timedelta(days=OLD) < p[0] <= day]
    if not old: return None, []
    used = [p for p in old if p[0] > day - datetime.timedelta(days=RECENT)] or [max(old, key=lambda p: p[0])]
    return sum(two_party(p[1], p[2], party) for p in used) / len(used), used


def election(year):
    d = datetime.date(year, 11, 2)
    return d + datetime.timedelta(days=(1 - d.weekday()) % 7)            # the first Tuesday after a Monday


def gallup(root=ROOT):
    return [(datetime.date.fromisoformat(r['last']), int(r['dem']), int(r['rep']), 'Gallup', r['label']) for r in table('gallup.csv', root)]


def before(year, days, party, polls):
    """Gallup's reading in hand so many days before an election, from the polls since the election before it."""
    return in_hand([p for p in polls if p[0] > election(year - 4)], election(year) - datetime.timedelta(days=days), party)


def weight(days):
    """How far the estimate has moved from the starting point to the polls: none 300 days out, all of the way on Election Day."""
    return max(0.0, 1 - max(0, days) / FADE)


def now(issues, leaders=EVEN):
    """The party in power's share if the vote were held now."""
    return EVE[0] + EVE[1] * issues + EVE[2] * leaders


def reading(day, root=ROOT):
    """What the forecast reads of the issues on a day (update.py keeps it with the day's inputs): dem, the Democratic share
    of the two-party vote they point to if the vote were held that day, the leaders even; trust, the Democrats' share of
    those who named either party; and the polls it is made from. None with no poll of the last year in hand."""
    day = min(datetime.date.fromisoformat(str(day)[:10]), ELECTION); i, used = in_hand(polls_2028(root), day, PARTY)
    if i is None: return None
    held = now(i)
    return {'dem': round(100 - held if PARTY == 'R' else held, 3), 'trust': round(100 - i if PARTY == 'R' else i, 3),
            'polls': [{'last': str(p[0]), 'pollster': p[3], 'dem': p[1], 'rep': p[2]} for p in used]}


_PAST = {}


def past(year, days, others=False):
    """The same for an election already held, so many days before it: the Democratic share the issues pointed to, from
    Gallup's reading in hand that day and Graefe's equation fitted to his scores for the elections before. The leaders are
    where they usually stand: even without a sitting president on the ballot, and otherwise the average of the sitting
    presidents before. None with no reading in hand. others: fitted to every other election instead, later ones too, for
    the elections before 1992, which have too few before them."""
    import numpy as np, pandas as pd, fundamentals as F
    if not _PAST:
        t = F.table(); nat = pd.read_csv('data/results.csv').groupby('year').nat2.first(); party = {int(r.year): 'D' if r.deminc else 'R' for r in t.itertuples()}
        share = {y: (float(nat[y]) if party[y] == 'D' else 100 - float(nat[y])) if y in nat.index else float(t.incvote[t.year == y].iloc[0]) for y in party}
        _PAST.update(party=party, share=share, scores=pd.read_csv(os.path.join(ROOT, 'scores.csv')), polls=gallup())
    party, scores = _PAST['party'][year], _PAST['scores']; x = before(year, days, party, _PAST['polls'])[0]
    if x is None: return None
    s = scores[scores.year != year] if others else scores[scores.year < year]
    a, b, c = np.linalg.lstsq(np.column_stack([np.ones(len(s)), s.issues, s.leaders]), s.year.map(_PAST['share']), rcond=None)[0]
    leaders = EVEN if year in OPEN else float(s.leaders[~s.year.isin(list(OPEN))].mean())
    held = float(a + b * x + c * leaders); return held if party == 'D' else 100 - held


def start(results='data/results.csv', older='data/abramowitz_data.csv'):
    """The party in power's average share in the elections without a sitting president, and how far eight in ten such
    results fall from it."""
    v = {int(r['year']): float(r['incvote']) for r in csv.DictReader(open(older))}
    for r in csv.DictReader(open(results)):
        if int(r['year']) in OPEN: v[int(r['year'])] = float(r['nat2']) if OPEN[int(r['year'])] == 'D' else 100 - float(r['nat2'])
    s = [v[y] for y in OPEN]; m = sum(s) / len(s); sd = (sum((x - m) ** 2 for x in s) / (len(s) - 1)) ** 0.5
    return m, SPREAD * sd * (1 + 1 / len(s)) ** 0.5


# ------------------------------------------------------------------------------------------------ the estimate of 2028
def polls_2028(root=ROOT):
    """Every poll of the question since the last election, oldest first."""
    since = election(YEAR - 4)
    m = [(datetime.date.fromisoformat(r['last']), int(r['dem']), int(r['rep']), 'Strength In Numbers/Verasight', r['first']) for r in table('monthly.csv', root) if r['dem']]
    return sorted((p for p in m + gallup(root) if p[0] > since), key=lambda p: (p[0], p[3]))


def on(day, polls, leaders, base, half):
    """The estimate as it stood on a day, from the polls that had ended by then. Shares are the Democrats', as
    everywhere on the page."""
    days = max(0, (ELECTION - day).days); i, used = in_hand(polls, day, PARTY); l, lead = in_hand(leaders, day, PARTY)
    r = {'date': str(day), 'days': days, 'weight': round(weight(days), 4), 'issues': None if i is None else round(100 - i, 3), 'polls': len(used),
         'leaders': None if l is None else round(100 - l, 3), 'leader_polls': len(lead)}
    held = None if i is None else now(i, EVEN if l is None else l); est = base if held is None else base + weight(days) * (held - base)
    h = half if l is None or i is None or days >= NARROW else EVE_HALF + (half - EVE_HALF) * days / NARROW
    r.update(now=None if held is None else round(100 - held, 3), estimate=round(100 - est, 3), low=round(100 - est - h, 3), high=round(100 - est + h, 3))
    return r, used, lead


def build(today=None, root=ROOT, out=OUT, history=HISTORY):
    """The estimate of 2028 for the Research tab, with the path it has taken: worked out from the polls in hand on each
    day since the first of them. After Election Day it stays as it stood that day."""
    today = min(datetime.date.fromisoformat(str(today)[:10]) if today else datetime.date.today(), ELECTION)
    polls = [p for p in polls_2028(root) if p[0] <= today]
    if not polls: return None
    leaders = [(datetime.date.fromisoformat(r['last']), float(r['dem']), float(r['rep']), r['pollster'], r['source']) for r in table('leaders.csv', root)]
    base, half = start(); path, day = [], polls[0][0]
    while day <= today:                              # the days on which any figure moved, and the last
        r = on(day, polls, leaders, base, half)[0]; k = ('date', 'now', 'estimate', 'low', 'high')
        if not path or day == today or any(path[-1][x] != r[x] for x in k[1:]): path.append({x: r[x] for x in k})
        day += datetime.timedelta(days=1)
    cur, used, lead = on(today, polls, leaders, base, half)
    show = lambda p: {'last': str(p[0]), 'dem': p[1], 'rep': p[2], 'pollster': p[3]}
    alone = lambda p: {**show(p), 'alone': round(100 - now(two_party(p[1], p[2], PARTY)), 2)}      # what that poll by itself would give, the leaders even
    J = {**cur, 'year': YEAR, 'election': str(ELECTION), 'party': PARTY, 'counts_from': str(ELECTION - datetime.timedelta(days=FADE)), 'base': round(100 - base, 3), 'base_n': len(OPEN), 'half': round(half, 3),
         'used': [show(p) for p in used], 'leaders_used': [show(p) for p in lead], 'readings': [alone(p) for p in polls], 'path': path,
         'weights': {'issues': EVE[1], 'leaders': EVE[2]}, 'recent': RECENT, 'fade': FADE}
    if out:
        tmp = out + '.tmp'; json.dump(J, open(tmp, 'w'), indent=1); os.replace(tmp, out)
        if history: log(history, cur)
    return J


def log(path, cur):
    """A line for each day a figure moved, as it was published. The day's line is replaced if it moves again the same
    day; earlier lines are never changed."""
    row = {k: '' if cur[k] is None else str(cur[k]) for k in ('date', 'days', 'weight', 'issues', 'polls', 'leaders', 'leader_polls', 'now', 'estimate', 'low', 'high')}
    old = list(csv.DictReader(open(path, newline=''))) if os.path.exists(path) else []
    if old and all(old[-1].get(k) == v for k, v in row.items() if k not in ('date', 'days')): return
    if old and old[-1]['date'] == row['date']: old = old[:-1]
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path + '.tmp', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(row), lineterminator='\n'); w.writeheader(); w.writerows(old + [row])
    os.replace(path + '.tmp', path)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--text']:
        import pypdf
        sys.stdout.write('\n'.join(p.extract_text() or '' for p in pypdf.PdfReader(sys.argv[2]).pages))
    else:
        j = build(out=None, history=None); print(json.dumps({k: v for k, v in j.items() if k not in ('path', 'readings')}, indent=1))
