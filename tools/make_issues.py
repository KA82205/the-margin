"""The polls behind the Research tab's study of issues and leaders, from what tools/fetch_issues_leaders.py saved
through the samples workflow, read by issues.py's own rules:

  - data/issues/gallup.csv: Gallup's readings of which party would better handle the most important problem, from its
    trend page: those of the three years before each election since 1948, the ones that can be in hand in its last two,
    and all of them since the last one; and the reading of September 2026, which the trend page did not yet carry
    (news.gallup.com/poll/715523).
  - data/issues/monthly.csv: the monthly Strength In Numbers/Verasight poll's readings of the same question, a row for
    each report (empty where it did not ask), from the reports themselves.

update.py adds the later ones as they come (issues.refresh). The other two files are typed from Andreas Graefe's papers:
scores.csv, each election's scores the day before the vote (Research & Politics, 2016, doi 10.1177/2053168016679364),
and published.csv, the model's forecasts as published and the polling average of the same day (Research & Politics,
2025, doi 10.1177/20531680251367314).

    python tools/make_issues.py <folder>/issues      the folder tools/fetch_issues_leaders.py saved
"""
import datetime, os, sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, '.')
import issues as I

LATER = [('2026 Sep 1-17', datetime.date(2026, 9, 17), 33, 44)]
SPAN = 3 * 365


def main(folder):
    rows = I.gallup_table(open(os.path.join(folder, 'gallup.html'), encoding='utf-8', errors='replace').read())
    rows += [r for r in LATER if r[1] > rows[-1][1]]; year = lambda d: next(y for y in range(1948, 2100, 4) if I.election(y) >= d)
    kept = [r for r in rows if (I.election(year(r[1])) - r[1]).days <= SPAN or r[1] > I.election(I.YEAR - 4)]
    os.makedirs(I.ROOT, exist_ok=True)
    I.save('gallup.csv', [dict(zip(I.GALLUP_FIELDS, r)) for r in kept], I.GALLUP_FIELDS)
    monthly = os.path.join(folder, 'monthly'); out = []
    for i in I.links(open(os.path.join(monthly, 'page.html'), encoding='utf-8').read()):
        r = I.report(I.pdf_text(open(os.path.join(monthly, i + '.pdf'), 'rb').read()))
        out.append({k: '' if v is None else v for k, v in {'id': i, **{k: r[k] for k in I.MONTHLY_FIELDS[1:]}}.items()})
    I.save('monthly.csv', sorted(out, key=lambda r: r['last']), I.MONTHLY_FIELDS)
    print(len(kept), 'of', len(rows), 'Gallup readings and', sum(r['dem'] != '' for r in out), 'of', len(out), 'monthly ones written to', I.ROOT)


if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]))
