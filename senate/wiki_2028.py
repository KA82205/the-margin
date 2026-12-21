"""The seats up in a coming Senate election, read from Wikipedia's page for the year ("2028 United States Senate
elections"): each seat's state, whether it is a special election, the senator holding it and their party, whether the
senator is running ("Incumbent running", "Incumbent retiring", "intent unknown"), and the candidates declared so far
with their parties. Wikipedia's text is CC BY-SA 4.0.

    seats(text) -> list of {'state', 'special', 'incumbent', 'incumbent_party', 'status', 'running', 'declared'}
"""
import re
import wiki_polls as WP

ABBR = {'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE',
        'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS', 'Kentucky': 'KY',
        'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
        'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
        'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI',
        'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
        'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'}
NAMES = {v: k for k, v in ABBR.items()}
PARTY = (('Democratic', 'D'), ('Republican', 'R'), ('Independent', 'I'), ('Libertarian', 'L'), ('Green', 'G'))


def party_code(v):
    for name, code in PARTY:
        if name in (v or ''): return code
    return None


def tables(text):
    """The wikitables of the 'Race summary' section, and only of it (to the next heading of its level): (is_special,
    table text), a table counting as special when the nearest heading above it says so."""
    m = re.search(r'\n(=+)\s*Race summary\s*=+', text)
    if not m: return []
    level = len(m.group(1)); end = re.search(r'\n={1,%d}\s*[^=\n]+?\s*={1,%d}\s*\n' % (level, level), text[m.end():])
    sec = text[m.end(): m.end() + end.start()] if end else text[m.end():]
    out = []
    for t in re.finditer(r'\{\|.*?\n\|\}', sec, flags=re.S):
        heads = re.findall(r'\n=+\s*([^=\n]+?)\s*=+', sec[:t.start()])
        out.append((bool(heads) and 'special' in heads[-1].lower(), t.group(0)))
    return out


def cells(row):
    """A row's cells: each line starting with | or ! begins one; 'attributes | value' keeps the value."""
    out = []
    for line in re.split(r'\n(?=[|!])', row.strip()):
        line = line.lstrip('|!').strip()
        if not line or line.startswith('-'): continue
        parts = WP.top_split(line, '|')
        out.append(parts[-1].strip() if len(parts) > 1 and ('=' in parts[0] or re.search(r'party shading', parts[0], flags=re.I)) else line)
    return out


def senator(v):
    m = re.search(r'\{\{\s*Sort ?name\s*\|\s*([^|}]+)\|\s*([^|}]+)', v or '', flags=re.I)
    if m: return f'{m.group(1).strip()} {m.group(2).strip()}'
    v = WP.clean(v or '').strip()
    return None if not v or v.lower().startswith(('to be appointed', 'vacant', 'tbd')) else v


# Words no person's name is made of: an agency, an outlet, a placeholder. A "name" with one of them was read from the wrong place.
NOT_NAMES = frozenset(('commission committee department agency bureau association council news network tribune gazette journal radio television '
                       'wikipedia ballotpedia politico campaign party election elections senate candidate candidates declared declined withdrawn '
                       'none unknown undeclared vacant tbd incumbent fec cnn nbc abc cbs npr tv').split())


def _templates(s):
    """(s with every {{...}} taken out, the party a {{Party stripe|...}} in it names or None). A template inside another goes
    with it; {{nowrap|x}} and {{small|x}} keep their text, {{Sortname|First|Last}} reads as "First Last", and a stray }} is dropped."""
    out, i, stripe = [], 0, None
    while i < len(s):
        if s.startswith('{{', i):
            depth, j = 0, i
            while j < len(s):
                if s.startswith('{{', j): depth += 1; j += 2
                elif s.startswith('}}', j):
                    depth -= 1; j += 2
                    if depth == 0: break
                else: j += 1
            parts = WP.top_split(s[i + 2: j - 2 if depth == 0 else len(s)], '|'); kind = parts[0].strip().lower()
            if kind == 'party stripe' and stripe is None: stripe = party_code(' '.join(parts[1:]))
            elif kind in ('nowrap', 'small', 'nobr') and len(parts) > 1: out.append(_templates(parts[1])[0])
            elif kind in ('sortname', 'sort name') and len(parts) > 2: out.append(f'{parts[1].strip()} {parts[2].strip()}')
            i = j
        elif s.startswith('}}', i): i += 2
        else: out.append(s[i]); i += 1
    return ''.join(out), stripe


def person(nm):
    """Whether a string reads as a person's name: letters, spaces and the . ' - " of "Jr.", "O'Brien", "Smith-Jones", and no word of
    an agency, an outlet or a placeholder (see NOT_NAMES)."""
    if not nm or len(nm) > 60 or not re.fullmatch(r'[^\W\d_]+(?:[ .\'’"“”\-]+[^\W\d_]+)*\.?', nm): return False
    return not any(w in NOT_NAMES for w in re.findall(r'[^\W\d_]+', nm.lower()))


def declared(v):
    """The candidates a seat's cell lists, [{'name', 'party'}], one per bullet. A citation is not read (its links name the
    publisher, not the candidate), a bullet's name is what it shows before the party in brackets (the link's label, or the plain
    text of a candidate with no page of their own), the party is the bracket's, else the {{Party stripe}}'s, else the text's,
    and a bullet whose name does not read as a person's (a template left over, an agency, an outlet, a placeholder) is left out."""
    v = re.sub(r'<!--.*?-->', '', v or '', flags=re.S)
    v = re.sub(r'<ref\b[^>]*/>', '', v); v = re.sub(r'<ref\b[^>]*>.*?</ref>', '', v, flags=re.S)
    out = []
    for item in re.findall(r'\*([^\n]+)', v):
        item = re.sub(r'<ref\b.*', '', item)                       # a citation the line ends inside of
        if 'TBD' in item and '[[' not in item: continue
        text, stripe = _templates(item); shown = WP.clean(text)
        party = next((p for p in reversed([party_code(g) for g in re.findall(r'\(([^()]*)\)', shown)]) if p), None) or stripe or party_code(shown)
        head = re.split(r'\s+[–—-]+\s+|\s*[,;:](?:\s|$)', shown.split('(')[0], 1)[0]
        nm = re.sub(r'\s+', ' ', head).strip(' *#:;,–—-')
        if person(nm): out.append({'name': nm, 'party': party})
    return out


def status_of(v):
    """(the status as written, running): True for a senator running again, False for one who is not (retiring, running
    for another office, beaten in the primary, resigned, died), None when the page says it is not known."""
    s = WP.clean(v or '').strip(' |'); low = s.lower()           # a cell's own | left in front of the words is not part of them
    if re.search(r'intent unknown|undecided|not yet (?:announced|decided)|unknown', low): return s, None
    if re.search(r'retir|not running|not seek|declin|lost|defeat|resign|died|death|term.limited|withdr|running for (?!re-?election\b|a (?:second|third|fourth|fifth|full) term|another term)\w', low): return s, False
    if re.search(r'\brunning\b|seeking re-?election|seeking a (?:second|third|fourth|fifth|full) term', low): return s, True
    return s, None


def seats(text):
    out = []
    for special, tab in tables(text):
        for row in tab.split('\n|-')[1:]:
            st = re.search(r'^\s*!\s*\[\[[^\]|]*\|\s*([A-Za-z ]+?)\s*\]\]', row)
            if not st or st.group(1) not in ABBR: continue
            c = cells(row); c = c[1:]                           # the state's own cell first
            sen, party = c[0] if c else '', party_code(c[1]) if len(c) > 1 else None
            cand = next((x for x in c if 'Plainlist' in x or x.lstrip().startswith('*')), '')
            stat_cell = next((x for x in reversed(c) if x is not cand and re.search(r'incumbent|appointee|retir|running|elected|open', WP.clean(x), flags=re.I)), '')
            status, running = status_of(stat_cell)
            out.append({'state': ABBR[st.group(1)], 'special': special, 'incumbent': senator(sen), 'incumbent_party': party,
                        'status': status, 'running': running, 'declared': declared(cand)})
    return out
