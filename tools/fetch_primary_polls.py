"""Wikipedia's national polls of the presidential nomination races, saved for the Research tab's study of early leaders.
Run on GitHub's servers by the samples workflow (script tools/fetch_primary_polls.py), since Wikipedia cannot be reached
from everywhere the code is worked on.

    python tools/fetch_primary_polls.py <folder> [first year]   ->   <folder>/primary_polls/pages.json  {title: {title, timestamp, text}}
                                                                     <folder>/primary_polls/html.json   {title: {title, revid, html}}

For each party's race from 1972 to 2028, the page of its national polls under each name Wikipedia has used for one
("Nationwide opinion polling for the 2008 Democratic Party presidential primaries", "Opinion polling for ...") and the page
of the primaries themselves (where the older races keep their polls). Titles with no page are skipped. Each page that
was found is also saved as Wikipedia renders it (its tables with every merged cell in place).
"""
import json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'house'))
import wiki_house as WH


def titles(first=1972, last=2028):
    out = []
    for y in range(first, last + 1, 4):
        for p in ('Democratic', 'Republican'):
            race = f'{y} {p} Party presidential primaries'
            out += [f'Nationwide opinion polling for the {race}', f'Opinion polling for the {race}', race]
    return out


def main(out, first):
    d = os.path.join(out, 'primary_polls'); os.makedirs(d, exist_ok=True)
    want = titles(first)
    got = WH.fetch(want)
    json.dump(got, open(os.path.join(d, 'pages.json'), 'w'))
    print(len(got), 'pages of', len(want), 'titles;', {t: len(p['text']) for t, p in sorted(got.items())})
    html = {}
    for t in sorted({p['title'] for p in got.values()}):
        r = WH._api({'action': 'parse', 'page': t, 'prop': 'text|revid', 'redirects': 1})['parse']
        html[t] = {'title': r['title'], 'revid': r.get('revid'), 'html': r['text']}; time.sleep(1.5)
    json.dump(html, open(os.path.join(d, 'html.json'), 'w'))
    print(len(html), 'pages as rendered;', sum(len(p['html']) for p in html.values()), 'characters')


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0] if a else 'samples', int(a[1]) if len(a) > 1 and a[1].isdigit() else 1972)
