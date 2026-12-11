"""The record of national polls of the open nomination races, 1972 to 2024, for the Research tab's study of the early
leaders (data/frontrunners/polls.csv): each poll that ended in the 420 days before the race's first contest, read by
frontrunners.py's rules, from

  - Wikipedia (CC BY-SA 4.0), its pages of the primaries and of their national polls as tools/fetch_primary_polls.py
    saves them through the samples workflow (html.json: each page as Wikipedia renders it, with its revision);
  - data/frontrunners/extra_polls.csv, for the races and weeks Wikipedia has no national polls for: 1996's Republican
    race and 2004's Democratic race (Pew, Gallup, TIME/CNN, and the polls PollingReport.com lists), and the last weeks
    of 2000's Democratic race (Gallup and Pew), each poll with its source.

The polls of the 2028 races are read each day by update.py (frontrunners.live), not kept here.

    python tools/make_frontrunners.py <folder>/primary_polls      the folder tools/fetch_primary_polls.py saved
"""
import csv, datetime, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import frontrunners as FR

OUT = FR.RECORD


def pages(html, year, party):
    """The pages a race's polls are read from: its page of national polls where Wikipedia has one, else the page of the
    primaries."""
    p = FR.PARTY[party]
    return [t for t in sorted(html) if t.startswith(f'Nationwide opinion polling for the {year} {p} Party')] or [t for t in html if t == f'{year} {p} Party presidential primaries']


def main(folder):
    html = json.load(open(os.path.join(folder, 'html.json'), encoding='utf-8'))
    when = {t: (v.get('timestamp') or '')[:10] for t, v in json.load(open(os.path.join(folder, 'pages.json'), encoding='utf-8')).items()} if os.path.exists(os.path.join(folder, 'pages.json')) else {}
    extra = FR.extra_polls()
    rows = []
    for (year, party), (nominee, first) in sorted(FR.RACES.items()):
        first = datetime.date.fromisoformat(first); keep = lambda p: 0 <= (first - p['date']).days <= FR.SPAN
        got = []
        for t in pages(html, year, party):
            src = f"Wikipedia: {html[t].get('title') or t}" + (f" (revision {html[t]['revid']})" if html[t].get('revid') else f' (revision of {when[t]})' if when.get(t) else '')
            got += [dict(p, source=src) for p in FR.polls(html[t]['html'], year - 1) if keep(p)]
        got += [p for p in extra.get((year, party), []) if keep(p)]
        for p in sorted(got, key=lambda p: (p['date'], p['pollster'])):
            rows.append({'year': year, 'party': party, 'date': str(p['date']), 'days_before': (first - p['date']).days, 'pollster': p['pollster'],
                         'shares': FR.format_shares(p), 'source': p['source']})
        print(year, party, len(got), 'polls', '| none' if not got else f"{got[0]['date']} to {max(p['date'] for p in got)}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['year', 'party', 'date', 'days_before', 'pollster', 'shares', 'source']); w.writeheader(); w.writerows(rows)
    print(len(rows), 'polls written to', os.path.relpath(OUT, ROOT))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'samples', 'primary_polls'))
