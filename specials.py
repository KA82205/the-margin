"""Special elections to the House, for the Research tab's study of them: what each one points to for the national House
vote. Research only: the forecast does not read any of it.

The record (data/specials/specials.csv) holds every special election to the House from 1997 to 2026, made by
tools/make_specials.py from FiveThirtyEight's results (to 2024) and Wikipedia (the dates, the leans, and the results
after 2024). research.py scores it against the national House vote. Each day update.py reads the specials held since the
last November election (live() and step()), and the page shows them beside the record.

How a special is read (the same for the record and for the specials read each day):
- The round: the last round whose two leading candidates were a Democrat and a Republican (a general election, a runoff,
  the final count of a ranked-choice election, or an all-party first round that settled the seat). Its share is the
  Democrats' share of the votes the two parties' candidates won in it. A special with no such round (two candidates of
  one party, an unopposed one, a third party in second place) is left out.
- Specials held on the day of a regular November election are left out: they are part of that election.
- The lean: Cook's Partisan Voter Index for the district, as Wikipedia's page of the House election lists it (R+15 is
  -15), for the lines the special was held on: from the page of the election the special leads up to, or, if the state
  redrew its map for that election, from the page of the one before.
- What it points to: the share less the lean. A district that leans 15 points Republican and gives the Democrat 47% has
  voted as a country giving the Democrats 62% of the two-party vote would.

    python specials.py      what live() reads today: the specials held since the last November election
"""
import datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ROOT, 'house'))
import wiki_house as WH

YEAR = 2028                                          # the coming election
LIST = 'List of special elections to the United States House of Representatives'
SOURCE = 'https://en.wikipedia.org/wiki/List_of_special_elections_to_the_United_States_House_of_Representatives'
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
DATE = re.compile(r'(' + MONTHS + r')\s+(\d{1,2}),\s+(\d{4})')
ALL_REDRAWN = {2002, 2012, 2022}                     # every state with more than one seat drew new lines for these
REDRAWN = {2004: {'TX'}, 2006: {'GA'}, 2016: {'FL', 'NC', 'VA'}, 2018: {'PA'}, 2020: {'NC'}, 2024: {'AL', 'GA', 'LA', 'NC', 'NY'}}
# pages of House elections that give no lean: the nearest page drawn on the same lines (the 1992 lines to 2000, the
# 2002 lines from 2002)
SAME_LINES = {2000: 1998, 2002: 1998, 2004: 2006}
RANKED = {'AK', 'ME'}                                # House elections counted by ranked choice: their pages give every round in one box, so they are not read here


def general(y):
    """The regular November election of an even year: the Tuesday after the first Monday."""
    d = datetime.date(y, 11, 2)
    while d.weekday() != 1: d += datetime.timedelta(days=1)
    return d


def cycle(d):
    """(the November election a special leads up to, whether it was held on that day)."""
    y = d.year + (d.year % 2)
    if d > general(y): y += 2
    return y, d == general(y)


def dates(text):
    return [datetime.date(int(y), MONTHS.split('|').index(m) + 1, int(dd)) for m, dd, y in DATE.findall(text or '')]


def pick(rounds):
    """The round that counts, from a special's rounds in the order they were held, each a list of (name, party, votes)
    with party D, R or something else: (its place in the list, the Democratic two-party share, Democratic votes,
    Republican votes, the leading Democrat, the leading Republican), or None if no round had a Democrat and a Republican
    as its two leading candidates."""
    for i in range(len(rounds) - 1, -1, -1):
        c = [x for x in rounds[i] if x[2] is not None and x[2] > 0]
        if len(c) < 2: continue
        top = sorted(c, key=lambda x: -x[2])[:2]
        if sorted(p for _, p, _ in top) != ['D', 'R']: continue
        D = sum(v for _, p, v in c if p == 'D'); R = sum(v for _, p, v in c if p == 'R')
        lead = lambda p: max((x for x in c if x[1] == p), key=lambda x: x[2])[0]
        return i, 100 * D / (D + R), D, R, lead('D'), lead('R')
    return None


def lean_page(cyc, st, redrawn=None):
    """The year of the page whose lean fits the lines a special leading up to `cyc` was held on."""
    moved = cyc in ALL_REDRAWN or st in (redrawn if redrawn is not None else REDRAWN.get(cyc, set()))
    y = cyc - 2 if moved else cyc
    return SAME_LINES.get(y, y)


def leans(text, year):
    """{(state, district): Cook's lean} from a page of a House election."""
    return {(r['state'], r['district']): r['pvi'] for r in WH.rows(text, year) if r['pvi'] is not None}


def list_rows(text, after=None):
    """The rows of Wikipedia's list of special elections from the 105th Congress (1997) on, or only those held (or still
    to be held) after a date: {congress, state, district, held_by, won_by, date (None if not set), title}."""
    out, cong = [], None
    for chunk in re.split(r'\n\|-[^\n]*', text or ''):
        m = re.search(r'USCongressOrdinal\|(\d+)', chunk)
        if m: cong = int(m.group(1))
        u = re.search(r'\{\{\s*ushr\s*\|\s*([^|}]+?)\s*\|\s*([^|}]+)', chunk, re.I)
        if not u or cong is None or cong < 105: continue
        st = WH.STATES.get(u.group(1).strip(), u.group(1).strip().upper())
        dist = u.group(2).strip(); d = 0 if re.match(r'(?i)al|at', dist) else int(re.sub(r'\D', '', dist) or 0)
        cells = [l for l in chunk.split('\n') if l.startswith('|')]
        parties = [WH.party_code(p) for p in re.findall(r'Party cell\|([^}]+)\}\}', chunk)]
        if len(parties) < 2:                         # a row that names the party in the text: "Newt Gingrich (R) resigned"
            parties += [{'R': 'R', 'D': 'D'}.get(x) for x in re.findall(r'\(([DR])\)', WH.plain(chunk))][len(parties):]
        last = cells[-1] if cells else ''
        link = re.search(r'\[\[([^\]|#]+)', last); ds = dates(WH.plain(last))
        row = {'congress': cong, 'state': st, 'district': d, 'held_by': parties[0] if parties else None, 'won_by': parties[1] if len(parties) > 1 else None,
               'date': ds[-1] if ds else None, 'title': link.group(1).strip() if link and ds else None}
        if after is None or row['date'] is None or row['date'] > after: out.append(row)
    return out


ORD = lambda n: 'at-large' if n == 0 else f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def name(st, d):
    """"Kansas's 4th", as Wikipedia names a district."""
    return f"{WH.NAMES[st]}'s {ORD(d)}"


def rounds_from_page(text, st, d, shared=False):
    """The rounds of a special on its Wikipedia page: each results box with a Democrat and a Republican among its
    candidates, in page order (a party's own primary has only its own). Where the boxes name districts, those naming
    this one are kept; on a page shared by several races (the title asked for led to another page), only those, or
    failing any, the district's row in a table of special elections with each candidate's share. Alaska and Maine count
    House elections by ranked choice, and their pages give the rounds in one box: a special there is not read.
    Returns (rounds, note)."""
    bx = [b for b in WH.boxes(text) if {'D', 'R'} <= {c['party'] for c in b['candidates']}]
    mine = [b for b in bx if re.search(re.escape(WH.NAMES[st]) + r"[’']s? " + re.escape(ORD(d)), b['title'])]
    if mine or shared: bx = mine
    if st in RANKED and bx: return [], 'a ranked-choice count'
    rounds = [[(clean(c['name']), c['party'] if c['party'] in ('D', 'R') else 'O', c['votes']) for c in b['candidates']] for b in bx]
    if not rounds and shared:
        for chunk in re.split(r'\n\|-[^\n]*', text or ''):
            u = re.search(r'\{\{\s*ushr\s*\|\s*([^|}]+?)\s*\|\s*([^|}]+)', chunk, re.I)
            if not u or WH.STATES.get(u.group(1).strip(), u.group(1).strip().upper()) != st: continue
            dd = u.group(2).strip()
            if (0 if re.match(r'(?i)al|at', dd) else int(re.sub(r'\D', '', dd) or 0)) != d: continue
            c = [(clean(x['name']), x['party'] if x['party'] in ('D', 'R') else 'O', x['share']) for x in WH.candidates('\n'.join(l for l in chunk.split('\n') if l.lstrip().startswith('*')))]
            if {'D', 'R'} <= {p for _, p, _ in c}: rounds = [c]
    return rounds, None


def clean(n):
    """A candidate's name as a results box gives it, without what is left of a link ("[[James Gallagher (California
    politician)" is James Gallagher)."""
    n = re.sub(r'\[\[(?:[^\]|]*\|)?|\]\]', '', n or '')
    return re.sub(r'\s*\([^()]*\)\s*$', '', n).strip(" '")


def read_one(row, page, lean, redrawn, shared=False):
    """A special as the page shows it, from its list row, its page's text (shared: a page about several races), and the
    lean of its district (or None)."""
    cyc, same_day = cycle(row['date'])
    out = {'date': str(row['date']), 'cycle': cyc, 'state': row['state'], 'district': row['district'], 'name': name(row['state'], row['district']),
           'held_by': row['held_by'], 'won_by': row['won_by'], 'lean': lean, 'redrawn': redrawn, 'page': row['title']}
    if same_day: return dict(out, left_out='held with the November election')
    rounds, note = rounds_from_page(page, row['state'], row['district'], shared)
    if note: return dict(out, left_out=note)
    p = pick(rounds)
    if p is None: return dict(out, left_out='no round with a Democrat and a Republican as the two leading candidates' if rounds else 'no results yet')
    i, share, D, R, dn, rn = p
    shares = all(v is not None and v <= 100 for x in rounds for _, _, v in x) and D + R <= 100.5      # a table's shares, not votes
    out.update(share=round(share, 2), dem_votes=None if shares else int(D), rep_votes=None if shares else int(R), dem=dn, rep=rn,
               round='runoff' if i > 0 else 'first round' if len(rounds) > 1 else 'general')
    if lean is None: return dict(out, left_out='no lean for the district')
    return dict(out, points=round(share - lean, 2))


def live(today, get=None, year=YEAR):
    """The specials held since the last November election, and those still to come, as Wikipedia has them today:
    {'held': [...], 'coming': [{'name', 'date' or None}], 'pages': {title: timestamp}}. get(titles) -> {title: {title,
    timestamp, text}} (WH.fetch by default); year: the coming election."""
    get = get or WH.fetch; today = datetime.date.fromisoformat(str(today)[:10])
    last = general(year - 2)
    pages = get([LIST, WH.overview(year), WH.overview(year - 2)])
    if LIST not in pages: raise RuntimeError('the list of special elections could not be read')
    rows = list_rows(pages[LIST]['text'], after=last)
    held = [r for r in rows if r['date'] is not None and r['date'] <= today and r['title']]
    coming = [{'name': name(r['state'], r['district']), 'state': r['state'], 'district': r['district'], 'date': str(r['date']) if r['date'] else None}
              for r in rows if r['date'] is None or r['date'] > today]
    got = get(sorted({r['title'] for r in held})) if held else {}
    ov = pages.get(WH.overview(year), {}).get('text', '')
    redrawn = {s for s, k in WH.map_changes(ov).items() if k == 'enacted'}
    lean_now, lean_before = leans(ov, year), leans(pages.get(WH.overview(year - 2), {}).get('text', ''), year - 2)
    out = []
    for r in held:
        moved = r['state'] in redrawn
        lv = (lean_before if moved else lean_now).get((r['state'], r['district']))
        p = got.get(r['title'], {})
        out.append(read_one(r, p.get('text', ''), lv, moved, shared=bool(p) and p.get('title') != r['title']))
    stamps = {t: p['timestamp'] for t, p in list(pages.items()) + list(got.items())}
    return {'held': out, 'coming': coming, 'pages': stamps}


def step(held, today, got):
    """What the page shows. A special's reading is shown once the same reading (its share within a point, or the same
    reason for leaving it out) has been seen on two different days, so that an edit made and undone within hours never
    reaches the page; until a new reading has stood a day, the one shown before stays. A special leaves the page only
    when it has been missing from Wikipedia's list on two days running. held: the record kept from the day before (or
    None); today: 'YYYY-MM-DD'; got: today's live()."""
    held = held or {}; today = str(today)[:10]
    key = lambda s: s['date'] + ' ' + s['name']
    seen = {key(s): s for s in held.get('seen') or []}; shown = {key(s): s for s in held.get('shown') or []}
    alike = lambda a, b: (a.get('share') is None and b.get('share') is None and a.get('left_out') == b.get('left_out')) or \
        (a.get('share') is not None and b.get('share') is not None and abs(a['share'] - b['share']) <= 1)
    new_seen = []
    for s in got['held']:
        b = seen.get(key(s)); s = dict(s, since=b['since'] if b is not None and alike(s, b) else today)
        if s['since'] < today: shown[key(s)] = dict(s, read=today)
        new_seen.append(s)
    now = {key(s) for s in got['held']} | set(seen)          # missing today but there yesterday: kept one more day
    return {'read': today, 'seen': new_seen, 'shown': sorted((v for k, v in shown.items() if k in now), key=lambda s: s['date']), 'coming': got['coming'],
            'pages': got.get('pages', {})}


if __name__ == '__main__':
    r = live(datetime.date.today())
    print(json.dumps(r, indent=1, default=str))
