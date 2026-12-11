"""Senate back-test, step 20: special elections to the House as a national signal (Hunt). Research only.

The national mood the Senate and House forecasts start from is the Democratic share of the national House vote, half
from the approval-and-midterm forecast and half from the generic ballot (step 8). Here the specials held so far in the
cycle, each read as the national vote it points to (specials.py: the Democratic share less the district's lean; the
record is data/specials/specials.csv), are given a share of that mood beside the other two, at each distance from the
election, and the mood is scored against the national House vote:

    2018-2026   the national mood as the forecasts make it (data/senate/national_test.json), with the specials held by
                each date given 0, 10, 20, 25, 33 and 50 percent; a date with no special yet keeps the mood as it is
    1998-2026   the longer record, where no generic ballot is kept: the approval-and-midterm forecast alone, fitted on the
                elections before each one (data/senate/national_ideas.json), in June and a year out, with the specials
                held by then given the same shares

The weights are tried, not fitted, so nothing here is fitted on the years it is scored on.

    python senate/specials_test.py      writes data/senate/specials_test.json
"""
import json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
import specials as SPC

WEIGHTS = (0, 0.1, 0.2, 0.25, 1 / 3, 0.5)


def main():
    sp = pd.read_csv(os.path.join(ROOT, 'data', 'specials', 'specials.csv'), parse_dates=['date']); sp = sp[sp.left_out.isna()]
    so_far = lambda y, asof: sp[(sp.cycle == y) & (sp.date < asof)].points
    # 2018-2026: the national mood as the forecasts make it
    N = pd.DataFrame(json.load(open(os.path.join(ROOT, 'data', 'senate', 'national_test.json')))['national'])
    N['mood'] = 0.5 * N.fund_approval + 0.5 * N.generic
    got = [so_far(y, pd.Timestamp(SPC.general(int(y))) - pd.Timedelta(days=int(d))) for y, d in zip(N.year, N.days)]
    N['specials'] = [g.mean() if len(g) else np.nan for g in got]; N['n_specials'] = [len(g) for g in got]
    rows = []
    for w in WEIGHTS:
        f = np.where(N.specials.notna(), w * N.specials + (1 - w) * N['mood'], N['mood']); e = f - N.actual_house_vote
        r = {'weight': round(w, 3), 'miss': round(float(np.abs(e).mean()), 3), 'rmse': round(float(np.sqrt((e ** 2).mean())), 3),
             'without_2026': round(float(np.abs(e[N.year < 2026]).mean()), 3)}
        r.update({f'year_{y}': round(float(np.abs(e[N.year == y]).mean()), 3) for y in sorted(N.year.unique())})
        r.update({f'days_{d}': round(float(np.abs(e[N.days == d]).mean()), 3) for d in sorted(N.days.unique(), reverse=True)})
        rows.append(r)
    recent = pd.DataFrame(rows)
    # 1998-2026: approval and the midterm alone, in June and a year out
    nf = pd.read_csv(os.path.join(ROOT, 'data', 'senate', 'national_fundamentals.csv')).set_index('year')
    ideas = json.load(open(os.path.join(ROOT, 'data', 'senate', 'national_ideas.json')))['errors_by_year']
    long_rows = []
    for when, asof in (('june', lambda y: pd.Timestamp(f'{y}-06-01')), ('year', lambda y: pd.Timestamp(SPC.general(y)) - pd.Timedelta(days=365))):
        for y in range(1998, 2027, 2):
            res = float(nf.house_vote_dem[y]); base = res + ideas[f'{when}|approval, midterm'][str(y)] * (1 if nf.pres_party[y] == 'D' else -1)
            g = so_far(y, asof(y))
            for w in WEIGHTS:
                f = w * g.mean() + (1 - w) * base if len(g) else base
                long_rows.append({'when': when, 'year': y, 'weight': round(w, 3), 'n_specials': len(g), 'miss': abs(f - res)})
    L = pd.DataFrame(long_rows)
    longer = L.groupby(['when', 'weight']).apply(lambda g: pd.Series({'miss': round(g.miss.mean(), 3), 'to_2016': round(g[g.year <= 2016].miss.mean(), 3),
                                                                      'since_2018': round(g[g.year >= 2018].miss.mean(), 3)}), include_groups=False).reset_index()
    pd.set_option('display.width', 250)
    print('2018-2026, the national mood with the specials beside it (typical miss of the House vote, points)'); print(recent.to_string(index=False))
    print('1998-2026, approval and the midterm with the specials beside it'); print(longer.to_string(index=False))
    with open(os.path.join(ROOT, 'data', 'senate', 'specials_test.json'), 'w') as f:
        json.dump({'note': 'Typical miss (mean absolute error, points of the two-party House vote) of the national mood with the specials held so far given each weight.',
                   'recent_2018_2026': recent.to_dict('records'), 'longer_1998_2026': longer.to_dict('records'),
                   'readings': N[['year', 'days', 'fund_approval', 'generic', 'mood', 'specials', 'n_specials', 'actual_house_vote']].round(3).replace({np.nan: None}).to_dict('records')}, f, indent=1)
    return recent, longer


if __name__ == '__main__':
    main()
