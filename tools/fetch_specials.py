"""Wikipedia's record of special elections to the House, saved for the Research tab's study of them. Run on GitHub's
servers by the samples workflow (script tools/fetch_specials.py), since Wikipedia cannot be reached from everywhere the
code is worked on.

    python tools/fetch_specials.py <folder> [years]   ->   <folder>/specials/overviews.json, specials.json, states.json, list.json
                                                            each {title: {title, timestamp, text}}

overviews: each House election's overview page, 1998 to 2028 (its section on special elections names every special
           election of that Congress, with the date and the candidates' shares; its tables give each district's lean)
specials:  the page of every special election those sections point to
states:    each state's page of the election before and after each special (the district's lean, where the overview
           does not give it)
list:      Wikipedia's list of every special election to the House, with its date
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'house'))
import wiki_house as WH

LIST = 'List of special elections to the United States House of Representatives'
ORD = r'(?:\d+(?:st|nd|rd|th)|at-large)'


def section(text, name='Special elections'):
    """The text of a level-two section, from its heading to the next one."""
    m = re.search(r'^==\s*' + name + r'\s*==\s*$', text, re.M)
    if not m: return ''
    n = re.search(r'^==[^=].*==\s*$', text[m.end():], re.M)
    return text[m.end(): m.end() + n.start()] if n else text[m.end():]


def special_links(text):
    """Titles of the pages of special elections that a piece of wikitext links to."""
    out = set()
    for t in re.findall(r'\[\[([^\]|#]+)', text):
        t = t.strip()
        if re.search(r'special election', t, re.I) and re.search(ORD + r" congressional district", t): out.add(t)
    return out


def state_pages(titles):
    """The states' pages of the elections before and after each special election (both forms of the title)."""
    out = set()
    for t in titles:
        m = re.match(r'(\d{4}) (.+?)\'s ' + ORD + r' congressional district special election', t)
        if not m or m.group(2) not in WH.STATES: continue
        y = int(m.group(1)); after = y + (y % 2)
        for c in (after - 2, after, after + 2):
            out |= {WH.state_title(c, WH.STATES[m.group(2)], True), WH.state_title(c, WH.STATES[m.group(2)], False)}
    return sorted(out)


def main(out, years):
    d = os.path.join(out, 'specials'); os.makedirs(d, exist_ok=True)
    save = lambda name, pages: json.dump(pages, open(os.path.join(d, name + '.json'), 'w'))
    ov = WH.fetch([WH.overview(y) for y in years]); save('overviews', ov)
    print('overviews:', len(ov), 'of', len(years), {t[:4]: len(section(p['text'])) for t, p in ov.items()})
    lst = WH.fetch([LIST]); save('list', lst); print('list:', {t: len(p['text']) for t, p in lst.items()})
    links = set()
    for p in ov.values(): links |= special_links(section(p['text']))
    for p in lst.values(): links |= {t for t in special_links(p['text']) if re.match(r'(\d{4})', t) and int(t[:4]) >= years[0] - 1}
    sp = WH.fetch(sorted(links)); save('specials', sp)
    print('special elections:', len(sp), 'of', len(links), 'pages; missing:', sorted(links - set(sp))[:40])
    want = state_pages(set(sp) | links)
    st = WH.fetch(want); save('states', st); print('states:', len(st), 'pages of', len(want), 'titles asked for')


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0] if a else 'samples', [int(x) for x in a[1:] if x.isdigit()] or list(range(1998, 2030, 2)))
