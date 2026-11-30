"""Allan Lichtman's own ratings of his 13 keys for the coming election, read once a day from Wikipedia's "The Keys to the
White House" (its table of his predictions, CC BY-SA 4.0), for the Research tab only. Nothing the forecast reads.

The table gives one row an election: the year, the two nominees, the thirteen keys (True or False), the count of false keys,
his predicted winner and the actual winner. A row for the coming election appears once his call is published there. A key
that reads anything but True or False (an editor's "undecided", say) counts as not rated; a row whose keys are all rated
must agree with its own count of false keys, or it is not taken.

A reading is shown only once the same reading has stood on two different days (step): an edit can be made and undone
within hours, and the page should never show a rating that was on Wikipedia for a moment. A row that is taken away goes
the same way, a day later.

    python lichtman.py FILE.html     what the table in a saved copy of the page gives for the coming election
"""
import html.parser, re, sys, urllib.parse

YEAR = 2028                                          # the election this site forecasts
PAGE = 'The Keys to the White House'
URL = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'parse', 'page': PAGE, 'prop': 'text|revid', 'format': 'json', 'formatversion': '2'})
SOURCE = 'https://en.wikipedia.org/wiki/The_Keys_to_the_White_House'


class _Tables(html.parser.HTMLParser):
    """Every table on the page as rows of cell texts; footnote marks (<sup>) are left out."""
    def __init__(self):
        super().__init__(); self.tables, self.open, self.sup, self.cell = [], [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag == 'table': self.tables.append([]); self.open.append(len(self.tables) - 1)
        elif tag == 'tr' and self.open: self.tables[self.open[-1]].append([])
        elif tag in ('td', 'th') and self.open and self.tables[self.open[-1]]: self.cell = ['']; self.tables[self.open[-1]][-1].append(self.cell)
        elif tag == 'sup': self.sup += 1
        elif tag in ('br', 'p') and self.cell is not None: self.cell[0] += ' '

    def handle_endtag(self, tag):
        if tag == 'table' and self.open: self.open.pop(); self.cell = None
        elif tag == 'sup' and self.sup: self.sup -= 1
        elif tag in ('td', 'th'): self.cell = None

    def handle_data(self, data):
        if self.cell is not None and not self.sup: self.cell[0] += data


def _text(c):
    return ' '.join(c[0].split())


def ratings(page_html, year=YEAR):
    """His ratings for `year` from the page's table of predictions: {'keys': {'1': True/False/None, ...}, 'false': count or
    None, 'complete', 'incumbent', 'challenger', 'predicted'}, or None when the table has no row for that year. Raises if
    the table cannot be found or has changed shape, or if a fully rated row disagrees with its own count."""
    P = _Tables(); P.feed(page_html)
    for t in P.tables:
        if len(t) < 2: continue
        head = [_text(c) for c in t[0]]
        if not any(re.match(r'1\.\s*Party mandate', h) for h in head) or not any(h.startswith('Predicted winner') for h in head): continue
        col = {n: next((i for i, h in enumerate(head) if re.match(rf'{n}\.\s', h)), None) for n in range(1, 14)}
        fk = next((i for i, h in enumerate(head) if h.startswith('False keys')), None); pw = head.index(next(h for h in head if h.startswith('Predicted winner')))
        assert all(i is not None for i in col.values()) and fk is not None and list(col.values()) == sorted(col.values()), 'the table of predictions has changed shape'
        for r in t[1:]:
            cells = [_text(c) for c in r]
            if not cells or not re.match(rf'{year}\b', cells[0]): continue
            word = lambda i: cells[i] if i < len(cells) else ''
            keys = {str(n): True if word(i).startswith('True') else False if word(i).startswith('False') else None for n, i in col.items()}
            m = re.match(r'(\d+)\b', word(fk)); count = int(m.group(1)) if m else None
            complete = all(v is not None for v in keys.values())
            if complete: assert count == sum(v is False for v in keys.values()), f'{year}: the keys and the count of false keys disagree'
            name = lambda s: re.sub(r'\s*\((Democratic|Republican)\)\s*$', '', s).strip() or None
            return {'keys': keys, 'false': count if complete else None, 'complete': complete, 'incumbent': name(word(1)), 'challenger': name(word(2)), 'predicted': name(word(pw)) if complete else None}
        return None
    raise AssertionError('the table of predictions was not found on the page')


def step(held, today, got, revision):
    """The record after today's reading. `held` is the record so far (or None), `got` today's ratings (or None for no row).
    A reading becomes the one shown once it has been read on two different days; until then it waits."""
    held = dict(held or {}); seen = held.get('seen')
    if not seen or seen.get('row') != got: held['seen'] = {'row': got, 'since': today}
    elif seen['since'] < today: held['shown'] = got
    held['read'], held['revision'] = today, revision
    held.setdefault('shown', None)
    return held


if __name__ == '__main__':
    print(ratings(open(sys.argv[1]).read()))
