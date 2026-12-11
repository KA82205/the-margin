"""The early leaders in the national polls of the presidential nomination races, for the Research tab's study of them:
does the candidate ahead in the polls a year before the first contest go on to win the nomination? Research only: the
forecast does not read any of it.

The record (data/frontrunners/polls.csv) holds the national polls of each open nomination race from 1972 to 2024 that
ended in the 420 days before its first contest: those Wikipedia lists (its pages of the primaries, and of their national
polls), and, for the two races Wikipedia gives none for (1996's Republican race and 2004's Democratic race) and the last
weeks of 2000's Democratic race, the polls in data/frontrunners/extra_polls.csv, each with its source. It is made by
tools/make_frontrunners.py; research.py scores it. Each day update.py reads the polls of the 2028 races from Wikipedia
(live() and step()), and the page shows who leads them beside the record.

How the polls are read
- A poll's date is the last day it was in the field (or the day it was published, where that is all the page gives); its
  shares are those of the candidates it named. When a poll asked two versions of its question (with and without a name),
  the version with more names is used. Polling averages are left out.
- A stage of the race: the polls that ended in a window of days before the first contest (a year out: 300 to 420 days;
  six months out: 120 to 240; the eve: the last 45). Polls naming only two candidates are left out where others in the
  window name more. Each candidate's share is the mean of the polls in the window that named them; the leader is the
  candidate with the highest mean among those named in more than half of its polls.
- The leader counts as having won only if they were the party's nominee; a leader who never ran counts as one who did
  not win, since a year out it is not known who will run.

    python frontrunners.py      the 2028 races as Wikipedia has their polls today
"""
import csv, datetime, json, os, re, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ROOT, 'house'))
import wiki_house as WH

# Every open race since 1972: no president running for the party's nomination. (year, party): (nominee's surname, the
# first contest: the Iowa caucuses)
RACES = {(1972, 'D'): ('McGovern', '1972-01-24'), (1976, 'D'): ('Carter', '1976-01-19'), (1980, 'R'): ('Reagan', '1980-01-21'),
         (1984, 'D'): ('Mondale', '1984-02-20'), (1988, 'D'): ('Dukakis', '1988-02-08'), (1988, 'R'): ('Bush', '1988-02-08'),
         (1992, 'D'): ('Clinton', '1992-02-10'), (1996, 'R'): ('Dole', '1996-02-12'), (2000, 'D'): ('Gore', '2000-01-24'),
         (2000, 'R'): ('Bush', '2000-01-24'), (2004, 'D'): ('Kerry', '2004-01-19'), (2008, 'D'): ('Obama', '2008-01-03'),
         (2008, 'R'): ('McCain', '2008-01-03'), (2012, 'R'): ('Romney', '2012-01-03'), (2016, 'D'): ('Clinton', '2016-02-01'),
         (2016, 'R'): ('Trump', '2016-02-01'), (2020, 'D'): ('Biden', '2020-02-03'), (2024, 'R'): ('Trump', '2024-01-15')}
PARTY = {'D': 'Democratic', 'R': 'Republican'}
STAGES = {'year': (300, 420), 'six': (120, 240), 'eve': (0, 45)}
SPAN = 420                           # the record keeps the polls that ended in the last 420 days before the first contest
YEAR = 2028
RECORD = os.path.join(ROOT, 'data', 'frontrunners', 'polls.csv')
EXTRA = os.path.join(ROOT, 'data', 'frontrunners', 'extra_polls.csv')
SAME_SURNAME = {'Tom Bradley': 'T. Bradley'}     # two candidates of one race with one surname (1988: Bill and Tom Bradley)
DISPLAY = {'George Bush': 'George H. W. Bush'}     # names as the page gives them, where the tables' would be unclear
FIRST_2028 = '2028-01-17'            # the first contest of 2028, taken to fall where Iowa's did in 2024 (the third Monday of January); it only places the stage windows
AVERAGERS = re.compile(r'(?i)realclear|fivethirty|538|270\s*to\s*win|race to the wh|decision desk|silver bulletin|average|aggregat|polymarket|kalshi|predictit|nate silver|votehub|cook political')
NOT_A_CANDIDATE = re.compile(r'(?i)^(other|others|undecided|none|no one|someone else|unsure|not sure|don.t know|refused|would not vote|wouldn.t vote|no opinion|lead|margin|sample|moe|' +
                             r'poll|pollster|source|date|dates|field|fieldwork|publication|administered|n=|other.*undecided|undecided.*other|someone|neither|spread)')
MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
MONTH = re.compile(r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?', re.I)


# ---------------------------------------------------------------- a page's tables, as Wikipedia renders them
class _Tables(HTMLParser):
    """Every table of a rendered page: its rows of cells (text, header or not, bold or not, spans), and the heading it
    stands under. Footnote marks and hidden text are dropped."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.stack, self.heading, self._h, self.hide = [], [], '', None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); t = self.stack[-1] if self.stack else None
        hidden = tag == 'sup' and 'reference' in (a.get('class') or '') or 'display:none' in (a.get('style') or '').replace(' ', '') or \
            tag in ('style', 'script') or 'sortkey' in (a.get('class') or '') or 'mw-ref' in (a.get('class') or '')
        if tag not in ('br', 'img', 'hr', 'col', 'meta', 'link', 'input', 'wbr'): self.hide.append(hidden)
        if any(self.hide): return
        if tag == 'table': self.stack.append({'rows': [], 'row': None, 'cell': None, 'heading': self.heading})
        elif tag in ('h2', 'h3', 'h4') and not self.stack: self._h = []
        elif t is not None and tag == 'tr': t['row'] = []
        elif t is not None and tag in ('td', 'th') and t['row'] is not None:
            n = lambda k: int(re.sub(r'\D', '', a.get(k) or '1') or 1)
            t['cell'] = {'text': [], 'th': tag == 'th', 'rs': n('rowspan'), 'cs': n('colspan'), 'bold': False}
        elif t is not None and tag in ('b', 'strong') and t['cell'] is not None: t['cell']['bold'] = True
        elif t is not None and tag == 'br' and t['cell'] is not None: t['cell']['text'].append(' ')

    def handle_endtag(self, tag):
        if tag not in ('br', 'img', 'hr', 'col', 'meta', 'link', 'input', 'wbr') and self.hide:
            if self.hide.pop(): return
        if any(self.hide): return
        t = self.stack[-1] if self.stack else None
        if tag in ('td', 'th') and t is not None and t['cell'] is not None:
            c = t['cell']; c['text'] = re.sub(r'\s+', ' ', ''.join(c['text'])).strip()
            if t['row'] is not None: t['row'].append(c)
            t['cell'] = None
        elif tag == 'tr' and t is not None and t['row'] is not None:
            t['rows'].append(t['row']); t['row'] = None
        elif tag == 'table' and t is not None:
            self.stack.pop(); self.tables.append({'heading': t['heading'], 'grid': _grid(t['rows'])})
        elif tag in ('h2', 'h3', 'h4') and self._h is not None:
            self.heading = re.sub(r'\s+', ' ', ''.join(self._h)).replace('[edit]', '').strip(); self._h = None

    def handle_data(self, data):
        if any(self.hide): return
        if self.stack and self.stack[-1]['cell'] is not None: self.stack[-1]['cell']['text'].append(data)
        elif self._h is not None: self._h.append(data)


def _grid(rows):
    """Rows of cells laid out on a grid: a cell that spans rows or columns fills each place it covers."""
    out, below = [], {}
    for r in rows:
        line, c, i = [], 0, 0
        while i < len(r) or any(k >= c for k in below):
            if c in below:
                n, cell = below[c]; line.append(cell)
                if n > 1: below[c] = (n - 1, cell)
                else: del below[c]
                c += 1; continue
            if i >= len(r): line.append(None); c += 1; continue
            cell = r[i]; i += 1
            for _ in range(max(1, min(cell['cs'], 60))):
                line.append(cell)
                if cell['rs'] > 1: below[c] = (cell['rs'] - 1, cell)
                c += 1
        out.append(line)
    return out


def tables(html):
    p = _Tables(); p.feed(html or ''); return p.tables


# ---------------------------------------------------------------- polls from the tables
def end_parts(text):
    """The last day a cell's dates name, as (year or None, month, day): 'Dec 28, 2006 – Jan 3, 2007' is (2007, 1, 3),
    'Sep. 1991' (1991, 9, 15), 'January 31 – February 3' (None, 2, 3). None if it names no month."""
    t = (text or '').replace('–', '-').replace('—', '-')
    iso = re.findall(r'(\d{4})-(\d{2})-(\d{2})', t)
    if iso: y, m, d = iso[-1]; return int(y), int(m), int(d)
    ms = list(MONTH.finditer(t))
    if not ms: return None
    m = ms[-1]; month = MONTHS.index(m.group(1).lower()[:3]) + 1
    years = [int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-4]\d)\b', t)]
    after = re.findall(r'\b(\d{1,2})\b', re.split(r',|\d{4}', t[m.end():m.end() + 14])[0])
    before = t[max(0, m.start() - 12):m.start()]
    nums = re.findall(r'\b(\d{1,2})\b', before) if not re.search(r'\d{4}|[A-Za-z]{3}', before.split('-')[-1] if '-' in before else before) else []
    day = int(after[-1]) if after else int(nums[-1]) if nums else 15
    return (years[-1] if years else None), month, day


def end_date(text, year=None):
    """end_parts() as a date, a date with no year taking the one given. None if it names no month or no year is known."""
    e = end_parts(text)
    if e is None: return None
    y, m, d = e; y = y or year
    return _date(y, m, d) if y else None


def _date(y, m, d):
    try: return datetime.date(y, m, d)
    except ValueError: return None


def share(text):
    """A cell's share: '46%' is 46, '<1%' 0.5; a dash, a question mark or nothing is None."""
    t = (text or '').replace('%', '').replace(' ', '').strip()
    if re.match(r'^<\s*1', t): return 0.5
    m = re.match(r'^(\d{1,3}(?:\.\d+)?)\b', t)
    return float(m.group(1)) if m and float(m.group(1)) <= 100 else None


def key(name):
    """The name a candidate is known by across a race's tables: the surname ('Hillary Clinton' and 'Clinton' are one),
    with 'Jr.' kept ('Donald Trump Jr.' is 'Trump Jr.')."""
    n = re.sub(r'\(.*?\)|\[.*?\]', '', name or '').replace('’', "'").strip()
    if n in SAME_SURNAME: return SAME_SURNAME[n]
    jr = re.search(r',?\s+Jr\.?$', n)
    n = re.sub(r',?\s+(Jr|Sr|II|III|IV)\.?$', '', n).strip()
    parts = n.split()
    return (parts[-1] + (' Jr.' if jr else '')) if parts else ''


SKIP = re.compile(r'(?i)state|iowa|hampshire|carolina|nevada|michigan|head-to-head|favorab|aggregat|average|second choice|first and second|caucus|results|delegates|endorse|graphical')


def polls(html, year=None):
    """Every poll in a page's tables of national polls: {date, pollster, shares {surname: share}, names {surname: name},
    heading}. A table counts if it has a column of poll sources, one of dates and at least three candidates, and does not
    stand under a heading of state polls, head-to-head polls, favorability or polling averages; a poll counts if it gives
    at least two candidates a share. A date with no year takes it from the rows around it (the tables run from the
    newest poll down, or from the oldest up), or from the table's heading."""
    out = []
    for tb in tables(html):
        if SKIP.search(tb['heading']): continue
        g = [r for r in tb['grid'] if r]
        h0 = next((i for i, r in enumerate(g[:6]) if any(c is not None and re.search(r'(?i)poll source|pollster|polling firm|^source$', c['text']) for c in r)), None)
        if h0 is None: continue
        h1 = h0 + 1
        while h1 < len(g) and h1 < h0 + 3 and all(c is None or c['th'] for c in g[h1]) and not any(c is not None and share(c['text']) is not None for c in g[h1]): h1 += 1
        width = max(len(r) for r in g)
        label = []
        for c in range(width):
            parts = []
            for r in g[h0:h1]:
                cell = r[c] if c < len(r) else None
                if cell is not None and cell['text'] and cell['text'] not in parts: parts.append(cell['text'])
            label.append(' '.join(parts).strip())
        col = lambda rx: next((i for i, h in enumerate(label) if re.search(rx, h, re.I)), None)
        src, when = col(r'poll source|pollster|polling firm|^source$'), col(r'date|publication|administered|fieldwork|conducted')
        if src is None or when is None: continue
        cands = [i for i, h in enumerate(label) if i not in (src, when) and h and not NOT_A_CANDIDATE.search(h) and not re.search(r'(?i)sample|margin|error|size|lead|^n$', h)]
        if len(cands) < 3: continue
        rows = []
        for r in g[h1:]:
            if len(r) <= max(cands + [src, when]): continue
            s_, d = r[src], r[when]
            if s_ is None or d is None or not s_['text'] or AVERAGERS.search(s_['text']) or re.search(r'(?i)poll source|pollster', s_['text']): continue
            e = end_parts(d['text'])
            if e is None: continue
            sh, names = {}, {}
            for i in cands:
                v = share(r[i]['text']) if r[i] is not None else None
                if v is not None: sh[key(label[i])] = v; names[key(label[i])] = label[i]
            if len(sh) >= 2: rows.append((e, s_['text'][:80], sh, names))
        # years for dates that give none: from the rows around them, the order of the table, or its heading
        known = [(y, m, dd) for (y, m, dd), *_ in rows if y]
        down = len(known) > 1 and known[0] > known[-1]
        hy = [int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-4]\d)\b', tb['heading'])]
        cy = (max(hy) if down else min(hy)) if hy else year; prev = None
        for (y, m, dd), src_, sh, names in rows:
            if y: cy = y
            elif cy is not None and prev is not None:
                if down and m > prev: cy -= 1
                elif not down and m < prev: cy += 1
            prev = m
            day = _date(y or cy, m, dd) if (y or cy) else None
            if day is not None: out.append({'date': day, 'pollster': src_, 'shares': sh, 'names': names, 'heading': tb['heading']})
    # the same poll in two tables (a field with and without a name): kept once, with the most names
    best = {}
    for p in out:
        k = (p['date'], p['pollster'].lower()[:25])
        if k not in best or len(p['shares']) > len(best[k]['shares']): best[k] = p
    return sorted(best.values(), key=lambda p: (p['date'], p['pollster']))


# ---------------------------------------------------------------- the leader at a stage
def stage(ps, first, lo, hi):
    """The candidates' mean shares in the polls that ended between `hi` and `lo` days before the first contest:
    {n, means {surname: (mean, polls naming them)}, leader, share, second, second_share, lead} (leader None if no poll).
    A poll naming two candidates only is left out when others in the window name more (it asked a head-to-head
    question); the leader is the candidate with the highest mean among those named in more than half of the window's
    polls."""
    first = datetime.date.fromisoformat(str(first)[:10]); w = [p for p in ps if lo <= (first - p['date']).days <= hi]
    if any(len(p['shares']) >= 3 for p in w): w = [p for p in w if len(p['shares']) >= 3]
    means = {}
    for p in w:
        for k, v in p['shares'].items(): means.setdefault(k, []).append(v)
    means = {k: (sum(v) / len(v), len(v)) for k, v in means.items()}
    ok = sorted(((m, k) for k, (m, n) in means.items() if n > len(w) / 2), reverse=True)
    lead = ok[0][0] - ok[1][0] if len(ok) > 1 else None
    return {'n': len(w), 'means': means, 'leader': ok[0][1] if ok else None, 'share': ok[0][0] if ok else None,
            'second': ok[1][1] if len(ok) > 1 else None, 'second_share': ok[1][0] if len(ok) > 1 else None, 'lead': lead}


def stages(ps, first):
    """The three stages of a race: {'year': stage(...), 'six': ..., 'eve': ...}."""
    return {k: stage(ps, first, lo, hi) for k, (lo, hi) in STAGES.items()}


# ---------------------------------------------------------------- the record
def parse_shares(text):
    """'Bob Dole 49; Phil Gramm 13' as ({'Dole': 49.0, 'Gramm': 13.0}, {'Dole': 'Bob Dole', 'Gramm': 'Phil Gramm'})."""
    sh, names = {}, {}
    for part in (text or '').split(';'):
        part = part.strip()
        if not part: continue
        name, v = part.rsplit(' ', 1); k = key(name)
        sh[k] = float(v); names[k] = name
    return sh, names


def format_shares(p):
    return '; '.join(f"{p['names'].get(k, k)} {v:g}" for k, v in sorted(p['shares'].items(), key=lambda kv: -kv[1]))


def extra_polls(path=EXTRA):
    """The polls of data/frontrunners/extra_polls.csv: {(year, party): [poll]}, each with its source."""
    out = {}
    for r in csv.DictReader(open(path, encoding='utf-8')):
        sh, names = parse_shares(r['shares'])
        out.setdefault((int(r['year']), r['party']), []).append({'date': datetime.date.fromisoformat(r['end']), 'pollster': r['pollster'], 'shares': sh, 'names': names,
                                                                 'source': r['source'], 'note': r['note']})
    return out


def record(path=RECORD):
    """data/frontrunners/polls.csv: {(year, party): [poll]}, each poll {date, pollster, shares, names, source}."""
    out = {}
    for r in csv.DictReader(open(path, encoding='utf-8')):
        sh, names = parse_shares(r['shares'])
        out.setdefault((int(r['year']), r['party']), []).append({'date': datetime.date.fromisoformat(r['date']), 'pollster': r['pollster'], 'shares': sh, 'names': names, 'source': r['source']})
    return out


# ---------------------------------------------------------------- the 2028 races, read each day
def page_title(party, year=YEAR):
    return f'Nationwide opinion polling for the {year} {PARTY[party]} Party presidential primaries'


_r = lambda v: None if v is None else round(v, 1)


def reading(st, names):
    """A stage() reading as the page shows it: the leader and the runner-up with their names, the candidates named in at
    least half of the polls with their means."""
    return {'n': st['n'], 'leader': st['leader'], 'name': names.get(st['leader'], st['leader']), 'share': _r(st['share']),
            'second': st['second'], 'second_name': names.get(st['second'], st['second']), 'second_share': _r(st['second_share']), 'lead': _r(st['lead']),
            'means': sorted([[k, names.get(k, k), _r(m), n] for k, (m, n) in st['means'].items() if n >= st['n'] / 2], key=lambda x: -x[2])[:8]}


def live(today, get_html=None, days=60, first=FIRST_2028):
    """Each 2028 race as Wikipedia lists its national polls today: who leads the polls that ended in the last `days`
    days, and each stage of the record whose window has opened (taking the first contest to be on `first`, which is not
    set yet): {party: {..., last, polls, stages {stage: {..., opens, closes, done}}}, 'pages': {title: revision}}."""
    get_html = get_html or (lambda t: WH._api({'action': 'parse', 'page': t, 'prop': 'text|revid', 'redirects': 1})['parse'])
    today = datetime.date.fromisoformat(str(today)[:10]); first_d = datetime.date.fromisoformat(first); out = {'pages': {}, 'first': first}
    for party in ('D', 'R'):
        p = get_html(page_title(party)); out['pages'][p.get('title', page_title(party))] = p.get('revid')
        ps = [x for x in polls(p.get('text') or p.get('html') or '', today.year) if x['date'] <= today]
        if not ps: raise ValueError(f'no polls read from {page_title(party)}')
        names = {}
        for x in ps: names.update(x['names'])
        got = dict(reading(stage(ps, today, 0, days), names), last=str(max(x['date'] for x in ps)), polls=len(ps), stages={})
        for k, (lo, hi) in STAGES.items():
            opens, closes = first_d - datetime.timedelta(days=hi), first_d - datetime.timedelta(days=lo)
            if today >= opens: got['stages'][k] = dict(reading(stage(ps, first_d, lo, hi), names), opens=str(opens), closes=str(closes), done=today > closes)
        out[party] = got
    return out


def step(held, today, got):
    """What the page shows: today's reading once each race has been read with the same leader on two different days
    (so a table broken by an edit for a few hours never reaches the page); until then the reading shown before."""
    held = held or {}; today = str(today)[:10]; seen = held.get('seen') or {}
    same = all(seen.get(p, {}).get('leader') == got[p]['leader'] and got[p]['leader'] is not None for p in ('D', 'R'))
    out = {'read': today, 'seen': {p: {'leader': got[p]['leader'], 'since': seen.get(p, {}).get('since', today) if same else today} for p in ('D', 'R')},
           'shown': held.get('shown'), 'pages': got.get('pages', {})}
    if same and min(out['seen'][p]['since'] for p in ('D', 'R')) < today: out['shown'] = {'read': today, 'first': got.get('first'), **{p: got[p] for p in ('D', 'R')}}
    return out


if __name__ == '__main__':
    print(json.dumps(live(datetime.date.today()), indent=1, default=str))
