"""The record of special elections to the House for the Research tab's study of them (data/specials/specials.csv): every
special from 1997 to 2026, read by specials.py's rules, from

  - Wikipedia (CC BY-SA 4.0), as tools/fetch_specials.py saves it through the samples workflow: the list of special
    elections (each one's date, the party that held the seat and the party that won it), the page of each special (its
    results, for those held in 1997 and from 2025 on) and the page of each House election (each district's lean, as Cook
    published it);
  - FiveThirtyEight's House results by candidate (CC BY 4.0, github.com/fivethirtyeight/election-results), for every
    special from 1998 to 2024: the rows of special elections are kept in data/specials/fivethirtyeight_house_specials.csv.

The specials held after the 2026 election are read each day by update.py (specials.live), not kept here.

    python tools/make_specials.py <folder>/specials [election_results_house.csv]
        <folder>/specials: what tools/fetch_specials.py saved; the second file, FiveThirtyEight's full results, refreshes
        the kept rows (without it the kept rows are used)
"""
import csv, json, os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import specials as SP
from specials import WH

OUT = os.path.join(ROOT, 'data', 'specials')
KEPT = os.path.join(OUT, 'fivethirtyeight_house_specials.csv')
COLS = ['race_id', 'cycle', 'state_abbrev', 'office_seat_name', 'stage', 'ranked_choice_round', 'candidate_name', 'ballot_party', 'votes', 'percent', 'winner', 'source']
STAGES = {'jungle primary': 0, 'general': 1, 'runoff': 2}
ONE_SEAT = {'AK', 'DE', 'MT', 'ND', 'SD', 'VT', 'WY'}           # FiveThirtyEight numbers these states' one seat as district 1


def rounds_538(F, st, d, year):
    """A special's rounds in FiveThirtyEight's results, in the order held: [(name, party, votes)] each, a candidate on
    several lines (New York's fusion parties) once, under the major party among their lines."""
    g = F[(F.state_abbrev == st) & (F.cycle == year) & (F.dist == (1 if d == 0 and st in ONE_SEAT else d))]
    out = []
    for (_, rnd), r in sorted(g.groupby(['race_id', g.ranked_choice_round.fillna(0)]), key=lambda kv: (STAGES[kv[1].stage.iloc[0]], kv[0][1])):
        by = r.groupby('candidate_name').agg(votes=('votes', 'sum'), lines=('ballot_party', lambda x: set(x.fillna(''))))
        party = lambda L: 'D' if L & {'DEM', 'DFL'} else 'R' if 'REP' in L else 'O'
        out.append(([(n, party(L), float(v)) for n, L, v in zip(by.index, by.lines, by.votes)], r.source.iloc[0]))
    return out


def main(folder, full=None):
    os.makedirs(OUT, exist_ok=True)
    if full:
        F = pd.read_csv(full, low_memory=False)
        F = F[(F.special == True) & F.candidate_name.notna()][COLS]                           # noqa: E712  a column of booleans
        F.to_csv(KEPT, index=False); print('kept', len(F), 'rows of FiveThirtyEight\'s specials')
    F = pd.read_csv(KEPT); F['dist'] = F.office_seat_name.str.extract(r'(\d+)')[0].astype(float).fillna(0).astype(int)
    load = lambda n: json.load(open(os.path.join(folder, n + '.json')))
    lst, ov, sp = load('list'), load('overviews'), load('specials')
    rows = SP.list_rows(lst[SP.LIST]['text'])
    LEAN = {int(t[:4]): SP.leans(p['text'], int(t[:4])) for t, p in ov.items()}
    redrawn = {**SP.REDRAWN, 2026: {s for s, k in WH.map_changes(ov[WH.overview(2026)]['text']).items() if k == 'enacted'}}
    out = []
    for r in rows:
        if r['date'] is None or r['date'] > SP.general(2026): continue
        cyc, _ = SP.cycle(r['date']); page = SP.lean_page(cyc, r['state'], redrawn.get(cyc, set()))
        lean = LEAN.get(page, {}).get((r['state'], r['district']))
        moved = cyc in SP.ALL_REDRAWN or r['state'] in redrawn.get(cyc, set())          # the state drew new lines for the election: the lean is the old lines'
        if 1998 <= r['date'].year <= 2024:
            R5 = rounds_538(F, r['state'], r['district'], r['date'].year)
            p = sp.get(r['title'] or '', {})
            s = SP.read_one(r, '', lean, moved)            # the date, the names and what is left out on the day; the rounds from FiveThirtyEight
            if 'left_out' not in s or s['left_out'] == 'no results yet':
                s.pop('left_out', None)
                pk = SP.pick([x for x, _ in R5])
                if pk is None: s['left_out'] = 'no round with a Democrat and a Republican as the two leading candidates' if R5 else 'no results'
                else:
                    i, share, D, R, dn, rn = pk
                    s.update(share=round(share, 2), dem_votes=int(D), rep_votes=int(R), dem=dn, rep=rn,
                             round='runoff' if i > 0 else 'first round' if len(R5) > 1 else 'general', source=R5[i][1])
                    if lean is None: s['left_out'] = 'no lean for the district'
                    else: s['points'] = round(share - lean, 2)
        else:
            p = sp.get(r['title'] or '', {})
            s = SP.read_one(r, p.get('text', ''), lean, moved, shared=bool(p) and p.get('title') != r['title'])
            s['source'] = 'https://en.wikipedia.org/wiki/' + (p.get('title') or r['title'] or '').replace(' ', '_')
        s['lean_page'] = page
        if s.get('share') is not None and not s.get('won_by'): s['won_by'] = 'D' if s['share'] > 50 else 'R'      # a row of the list that names no party for the winner
        out.append(s)
    cols = ['date', 'cycle', 'state', 'district', 'name', 'held_by', 'won_by', 'round', 'dem', 'rep', 'dem_votes', 'rep_votes', 'share', 'lean', 'lean_page', 'redrawn',
            'points', 'left_out', 'source']
    with open(os.path.join(OUT, 'specials.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader()
        for s in sorted(out, key=lambda s: (s['date'], s['state'], s['district'])): w.writerow(s)
    T = pd.DataFrame(out)
    print(len(T), 'specials,', int(T.left_out.isna().sum()), 'read;', T.left_out.value_counts().to_dict())


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[1] if len(a) > 1 else None)
