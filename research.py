"""Numbers for the Research tab that are not about the model: how far polling averages have stood from the result.
Writes data/research.json. Uses FiveThirtyEight's published polling averages for 1972-2016 (data/average_errors.csv)."""
import json
import numpy as np, pandas as pd

e = pd.read_csv('data/average_errors.csv')
H = [150, 120, 90, 60, 30, 14, 7, 1]
by_day = []
for d in H:
    n = e[(e.st == 'US') & (e.days == d)]; s = e[(e.st != 'US') & (e.days == d)]
    by_day.append({'days': d, 'national': round(float(2 * n.err.abs().mean()), 1), 'states': round(float(2 * s.err.abs().mean()), 1), 'elections': int(n.cycle.nunique()), 'state_averages': int(len(s))})
last = e[(e.st == 'US') & (e.days == 1)].sort_values('cycle')
by_year = [{'year': int(r.cycle), 'polls': round(float(2 * (r.avg - 50)), 1), 'result': round(float(2 * (r.res - 50)), 1), 'miss': round(float(2 * r.err), 1)} for r in last.itertuples()]
dem = sum(1 for r in by_year if r['miss'] > 0)
out = {'by_day': by_day, 'by_year': by_year, 'toward_dem': dem, 'years': len(by_year), 'mean_signed': round(float(np.mean([r['miss'] for r in by_year])), 1)}
json.dump(out, open('data/research.json', 'w'), indent=1)
print(by_day); print(by_year); print(dem, len(by_year), out['mean_signed'])

# ------------------------------------------------------------------------------------------------ further studies
import itertools
import fundamentals as F
res = pd.read_csv('data/results.csv')
NAMES = pd.read_csv('data/state_region_crosswalk.csv') if False else None

# 1 The Electoral College's tilt: the margin in the state that decided each election, against the national margin
tilt = []
for y, g in res.groupby('year'):
    g = g.sort_values('dem2', ascending=False); total = g.ev.sum(); dem_ev = g.ev[g.dem2 > 50].sum()
    o = g if dem_ev > total / 2 else g.iloc[::-1]
    tp = o[(o.ev.cumsum() > total / 2).values].iloc[0]
    tilt.append({'year': int(y), 'state': tp.state, 'state_margin': round(float(2 * (tp.dem2 - 50)), 1), 'national': round(float(2 * (g.nat2.iloc[0] - 50)), 1),
                 'tilt': round(float(2 * (tp.dem2 - g.nat2.iloc[0])), 1), 'winner': 'D' if dem_ev > total / 2 else 'R'})
out['tilt'] = {'years': tilt, 'toward_rep': sum(1 for x in tilt if x['tilt'] < -0.05), 'toward_dem': sum(1 for x in tilt if x['tilt'] > 0.05),
               'typical': round(float(np.mean([abs(x['tilt']) for x in tilt])), 1), 'largest': max(tilt, key=lambda x: abs(x['tilt']))}

# 2 Approval and the vote: the president's net approval in June against the party's share in November
t = F.table()
r = float(np.corrcoef(t.juneapp, t.incvote)[0, 1]); slope, icept = np.polyfit(t.juneapp, t.incvote, 1)
loo = []
for i in range(len(t)):
    m = np.arange(len(t)) != i; b1, b0 = np.polyfit(t.juneapp[m], t.incvote[m], 1); loo.append(float(t.incvote[i] - (b0 + b1 * t.juneapp[i])))
out['approval'] = {'points': [{'year': int(a.year), 'net': float(a.juneapp), 'share': round(float(a.incvote), 1), 'party': 'D' if a.deminc else 'R', 'miss': round(e, 1)} for a, e in zip(t.itertuples(), loo)],
                   'r': round(r, 2), 'slope10': round(float(10 * slope), 1), 'at_zero': round(float(icept), 1), 'miss': round(float(np.mean(np.abs(loo))), 1),
                   'side': int(sum(((a.incvote - e) > 50) == (a.incvote > 50) for a, e in zip(t.itertuples(), loo))), 'n': int(len(t)),
                   'even_at': round(float((50 - icept) / slope), 0)}

# 3 Which states are moving: each state's lean (its margin less the national margin), 2012 against 2024
st = res[res.state.str.len() == 2].copy(); st['lean'] = 2 * (st.dem2 - st.nat2)
L = st.pivot(index='state', columns='year', values='lean')
move = (L[2024] - L[2012]).dropna().sort_values()
close = lambda y: int(((2 * (st[st.year == y].dem2 - 50)).abs() < 5).sum())
out['movers'] = {'states': [{'state': s, 'from': round(float(L[2012][s]), 1), 'to': round(float(L[2024][s]), 1), 'move': round(float(v), 1)} for s, v in move.items()],
                 'toward_rep': int((move < -1).sum()), 'toward_dem': int((move > 1).sum()),
                 'close': [{'year': int(y), 'n': close(y), 'ev': int(st[(st.year == y) & ((2 * (st.dem2 - 50)).abs() < 5)].ev.sum()),
                            'states': sorted(st[(st.year == y) & ((2 * (st.dem2 - 50)).abs() < 5)].state)} for y in sorted(st.year.unique())],
                 'persist': round(float(np.corrcoef(L[2020].dropna(), L[2024].dropna())[0, 1]), 3), 'persist_1976': round(float(np.corrcoef(L[1972].dropna(), L[1976].dropna())[0, 1]), 2)}

# 4 Do the polls miss everywhere at once? Final state polling averages against results, 1972 to 2016
s1 = e[(e.st != 'US') & (e.days == 1)].copy(); s1['m'] = 2 * s1.err
cyc = s1.groupby('cycle').m
shared = float(cyc.mean().var(ddof=0) / s1.m.var(ddof=0))                      # the part of the scatter that is one election-wide miss
wide = s1.pivot(index='cycle', columns='st', values='m'); wide = wide.loc[:, wide.notna().sum() >= 8]
cor = wide.corr(min_periods=8).values; pair = float(np.nanmean(cor[np.triu_indices_from(cor, 1)]))
out['together'] = {'years': [{'year': int(c), 'states': int(len(g)), 'mean': round(float(g.mean()), 1), 'same_side': round(float(max((g > 0).mean(), (g < 0).mean())), 2),
                              'spread': round(float(g.std(ddof=0)), 1)} for c, g in cyc], 'shared': round(shared, 2), 'pair': round(pair, 2), 'states': int(wide.shape[1])}

# 5 The primaries and November. New Hampshire: the share of the party in office's candidate less the challenger's share in his own primary.
p = pd.read_csv('data/nh_primaries.csv').merge(t[['year', 'incvote', 'deminc', 'term1']], on='year'); p['gap'] = p.office_share - p.challenger_share
took = {1952: 0, 1956: 1, 1960: 0, 1964: 1, 1968: 0, 1972: 1, 1976: 0, 1980: 0, 1984: 1, 1988: 1, 1992: 0, 1996: 1, 2000: 0, 2004: 1, 2008: 0, 2012: 1, 2016: 0, 2020: 0, 2024: 0}
p['won'] = p.year.map(took)
def walk(cols, first=1976):
    """Each election from `first` estimated from an equation fitted to the elections before it."""
    errs = {}
    for y in p.year[p.year >= first]:
        past, row = p[p.year < y], p[p.year == y].iloc[0]
        b = np.linalg.lstsq(np.column_stack([np.ones(len(past))] + [past[c] for c in cols]), past.incvote.values, rcond=None)[0]
        errs[int(y)] = float(b[0] + sum(bj * row[c] for bj, c in zip(b[1:], cols)) - row.incvote)
    return errs
pa = p.merge(t[['year', 'juneapp']], on='year'); p['juneapp'] = pa.juneapp.values
w_gap, w_app, w_both = walk(['gap', 'term1']), walk(['juneapp', 'term1']), walk(['juneapp', 'term1', 'gap'])
mae = lambda d, y0=1976: round(float(np.mean([abs(v) for y, v in d.items() if y >= y0])), 2)
# the published record of Helmut Norpoth's Primary Model, first used in 1996: (year, its call, the winner), and each one's party
published = [(1996, 'Clinton', 'Clinton'), (2000, 'Gore', 'Bush'), (2004, 'Bush', 'Bush'), (2008, 'Obama', 'Obama'), (2012, 'Obama', 'Obama'), (2016, 'Trump', 'Trump'), (2020, 'Trump', 'Biden'), (2024, 'Harris', 'Trump')]
PARTY_OF = {'Clinton': 'D', 'Gore': 'D', 'Bush': 'R', 'Obama': 'D', 'Trump': 'R', 'Biden': 'D', 'Harris': 'D'}
out['primary'] = {'points': [{'year': int(a.year), 'gap': int(a.gap), 'share': round(float(a.incvote), 1), 'won': int(a.won), 'who': a.office_ran, 'against': a.challenger} for a in p.itertuples()],
                  'r': round(float(np.corrcoef(p.gap, p.incvote)[0, 1]), 2), 'stronger_won': int(((p.gap > 0) == (p.won == 1)).sum()), 'n': int(len(p)),
                  'lost_nh': [int(y) for y in p.year[p.office_won == 0]], 'lost_nh_won': int(p.won[p.office_won == 0].sum()),
                  'published': [{'year': y, 'call': c, 'winner': w, 'right': c == w, 'call_party': PARTY_OF[c], 'winner_party': PARTY_OF[w]} for y, c, w in published], 'published_right': sum(c == w for _, c, w in published),
                  'walk': {'primary': mae(w_gap), 'approval': mae(w_app), 'both': mae(w_both), 'since2008': {'primary': mae(w_gap, 2008), 'approval': mae(w_app, 2008), 'both': mae(w_both, 2008)}, 'n': len(w_gap),
                           'better_with': [y for y in w_both if abs(w_both[y]) < abs(w_app[y])]}}
# sitting presidents on the New Hampshire ballot, and what became of their party in November
SITTING = [1952, 1956, 1964, 1968, 1972, 1976, 1980, 1984, 1992, 1996, 2004, 2012, 2020, 2024]
LEFT_RACE = [1952, 1968, 2024]               # the president later left the race and his party nominated someone else
sit = p[p.year.isin(SITTING)]; weak, strong = sit[sit.office_share < 60], sit[sit.office_share >= 60]
out['primary']['sitting'] = {'n': int(len(sit)), 'weak': int(len(weak)), 'weak_won': int(weak.won.sum()), 'weak_years': [int(y) for y in weak.year], 'strong': int(len(strong)), 'strong_won': int(strong.won.sum()),
                             'strong_lost': [int(y) for y in strong.year[strong.won == 0]],
                             'points': [{'year': int(a.year), 'who': a.office_ran, 'share': int(a.office_share), 'won': int(a.won), 'left': int(a.year) in LEFT_RACE} for a in sit.itertuples()]}
out['primary']['r_approval'] = out['approval']['r']

# 6 The states a year out: Jay DeSart's long-range model (data/desart.csv, from his replication data, tools/make_desart.py).
# Each state from its last result, national head-to-head polls of the October before the election year, home states and
# the consecutive terms of the party in the White House. Scored on the 50 states, 2008-2024, against the results here: his
# published forecasts for 2020 and 2024; for 2008-2016 the model refitted on the elections before each one (his October
# polls for those years are of the two eventual nominees, which no one knew a year out). Beside it: every state voting as
# it did four years before; that map moved evenly by the national swing that happened (knowing the national vote in
# advance); and this site's back-tested forecast on the last day (data/backtest_states.csv), states called by its chances
# as the Back-tests tab counts them.
dl = pd.read_csv('data/desart.csv')
lrX = lambda q: np.column_stack([np.ones(len(q)), q.previous, q.polls, q.home, q.terms])
lrfit = lambda q: np.linalg.lstsq(lrX(q), q.result.values, rcond=None)[0]
assert np.allclose(lrfit(dl[dl.year <= 2020]), [-27.423, 1.017, 0.524, 2.544, -0.988], atol=5e-4), 'refitted on 1996-2020 it should give his Table 2'
act = res.set_index(['year', 'state']).dem2; nat2 = res.groupby('year').nat2.first()
lastday = pd.read_csv('data/backtest_states.csv').set_index(['year', 'state'])
NAMES = {k: v['name'] for k, v in json.load(open('data/results_2024.json')).items() if len(k) == 2}
lr_rows, lr_all = [], []
for y in (2008, 2012, 2016, 2020, 2024):
    q = dl[dl.year == y].copy(); q['refit'] = lrX(q) @ lrfit(dl[dl.year < y]); pub = bool(q.published.notna().all())
    if y == 2020: assert (q.refit - q.published).abs().max() < 0.01, 'his 2020 forecast is the model fitted on 1996-2016'
    q['fc'] = q.published.astype(float) if pub else q.refit
    q['actual'] = [act[(y, s)] for s in q.state]; q['last'] = [act[(y - 4, s)] for s in q.state]; q['even'] = q['last'] + nat2[y] - nat2[y - 4]
    m = lastday.loc[y].loc[list(q.state)]; won = q.actual.values > 50
    score = lambda f, p=None: {'called': int(((f.values > 50 if p is None else p > 0.5) == won).sum()), 'miss': round(float(np.mean(np.abs(f.values - q.actual.values))), 2)}
    e = q.fc - q.actual
    lr_rows.append({'year': y, 'kind': 'published' if pub else 'backtest', **score(q.fc), 'wrong': sorted(NAMES[s] for s in q.state[(q.fc.values > 50) != won]),
                    'lean': round(float(e.mean()), 2), 'same_side': round(float(max((e > 0).mean(), (e < 0).mean())), 2),
                    'last': score(q['last']), 'even': score(q.even), 'site': score(m['mean'], m.p_dem.values)})
    lr_all.append(q.assign(site=m['mean'].values, site_p=m.p_dem.values))
A = pd.concat(lr_all); won = A.actual.values > 50
total = lambda f, p=None: {'called': int(((A[f].values > 50 if p is None else A[p].values > 0.5) == won).sum()), 'of': int(len(A)), 'miss': round(float(np.mean(np.abs(A[f] - A.actual))), 2)}
# his published forecasts, each from polls of the October before the election year (PS: Political Science & Politics,
# 2021 and 2025; 2016 as his 2016 APSA paper published it, run on all of October 2015's polls; a first version, presented
# in October 2015 before they were all in, had Donald Trump winning 305 to 233): who it had winning, the electoral votes
# each way, his Democratic share of the two-party vote; for 2024 his simulations' chance for the Republican as well
pub = [(2016, 'October 2015', 'Clinton', (285, 253), 50.3, None), (2020, 'October 2019', 'Biden', (350, 188), 54.8, None), (2024, 'October 2023', 'the Republican', (312, 226), 50.7, 0.74)]
WHO = {2016: ('Clinton', 'Trump'), 2020: ('Biden', 'Trump'), 2024: ('Harris', 'Trump')}
def won_ev(y):
    g = res[res.year == y]; d = int(g.ev[g.dem2 > 50].sum()); return ('D', d, int(g.ev.sum()) - d) if d > g.ev.sum() / 2 else ('R', int(g.ev.sum()) - d, d)
published = []
for y, polls, call, ev, share, p in pub:
    w, a, b = won_ev(y); call_party = 'R' if call in ('Trump', 'the Republican') else 'D'
    published.append({'year': y, 'polls': polls, 'call': call, 'ev': list(ev), 'share': share, 'p_call': p, 'winner': WHO[y][0 if w == 'D' else 1], 'won_ev': [a, b],
                      'dem': WHO[y][0], 'result_share': round(float(nat2[y]), 1), 'right': call_party == w})
out['long_range'] = {'published': published, 'right': sum(x['right'] for x in published), 'years': lr_rows,
                     'model': total('fc'), 'last': total('last'), 'even': total('even'), 'site': total('site', 'site_p')}

# 7 Allan Lichtman's 13 keys: his ratings of each election as Wikipedia's "The Keys to the White House" lists them
# (data/lichtman13_wikipedia.csv: the retrospective table to 1980 and his predictions from 1984, CC BY-SA), read with his
# rule (six or more false keys and the party in office loses) and scored against the winner of the Electoral College, as
# everywhere on this site. For each key: how often it was true, in all 19 elections and in the 8 without the sitting
# president on the ballot (his key 3 false), as 2028 is. The 2028 standing of the six keys Fifty-Two Keys scores from data
# is read from its feed by update.py; the seven judgment keys are Lichtman's own calls and are not rated here.
NOMINEES = {1952: ('Stevenson', 'Eisenhower'), 1956: ('Eisenhower', 'Stevenson'), 1960: ('Nixon', 'Kennedy'), 1964: ('Johnson', 'Goldwater'), 1968: ('Humphrey', 'Nixon'),
            1972: ('Nixon', 'McGovern'), 1976: ('Ford', 'Carter'), 1980: ('Carter', 'Reagan'), 1984: ('Reagan', 'Mondale'), 1988: ('Bush', 'Dukakis'), 1992: ('Bush', 'Clinton'),
            1996: ('Clinton', 'Dole'), 2000: ('Gore', 'Bush'), 2004: ('Bush', 'Kerry'), 2008: ('McCain', 'Obama'), 2012: ('Obama', 'Romney'), 2016: ('Clinton', 'Trump'),
            2020: ('Trump', 'Biden'), 2024: ('Harris', 'Trump')}         # the party in office's nominee, then the other party's
lk = pd.read_csv('data/lichtman13_wikipedia.csv'); lk = lk[lk.year >= 1952]
lk_rows = []
for r in lk.itertuples():
    y = int(r.year); false = [i for i in range(1, 14) if getattr(r, f'key{i}') == 'F']
    assert len(false) == int(r.false_keys) and all(getattr(r, f'key{i}') in ('T', 'F') for i in range(1, 14)), f'Lichtman {y}: the ratings and the count disagree'
    lk_rows.append({'year': y, 'party': r.incumbent_party, 'nominee': NOMINEES[y][0], 'other': NOMINEES[y][1], 'false': false, 'kept': bool(took[y]),
                    'right': (len(false) < 6) == bool(took[y]), 'hindsight': y < 1984})
lk_open = [x for x in lk_rows if 3 in x['false']]
out['lichtman'] = {'years': lk_rows, 'n': len(lk_rows), 'right': sum(x['right'] for x in lk_rows), 'missed': [x['year'] for x in lk_rows if not x['right']],
                   'true': {str(i): sum(i not in x['false'] for x in lk_rows) for i in range(1, 14)}, 'open_n': len(lk_open),
                   'true_open': {str(i): sum(i not in x['false'] for x in lk_open) for i in range(1, 14)}, 'first_prediction': 1984}
assert out['lichtman']['n'] == 19 and out['lichtman']['open_n'] == 8 and out['lichtman']['missed'] == [2000, 2024], out['lichtman']['missed']

# 8 The PollyVote: a forecast made by averaging the forecasts of others (data/pollyvote.csv, from its replication files,
# tools/make_pollyvote.py). Every share is the party in power's share of the two-party vote, scored against the results
# here. Its last forecast in each election: as published for 2004-2024 (2016 and 2020, whose daily files are not public,
# as reported at the time: 52.5% for Hillary Clinton on Election Day 2016, by Sabato's Crystal Ball, and 52.1% for Joe
# Biden on November 2, 2020, the day before, by the Christian Post); 1992-2000 worked out afterward, by PollyVote, from
# the forecasts published at the time. And each kind of forecast against the average, in the four elections where its
# files hold every part: 2004, 2008, 2012 and 2024, the average made the same way each time (2012's published forecast,
# with index models as a fifth part, was 51.0% where the four-part average was 50.9%).
pv = pd.read_csv('data/pollyvote.csv')
IN_POWER = {1992: 'R', 1996: 'D', 2000: 'D', 2004: 'R', 2008: 'R', 2012: 'D', 2016: 'D', 2020: 'R', 2024: 'D'}
held = lambda y: float(nat2[y]) if IN_POWER[y] == 'D' else 100 - float(nat2[y])        # the party in power's share in the result
last1 = pv[pv.days == 1].set_index('year')
finals = {y: float(last1.published[y]) for y in (2004, 2008, 2012, 2024)}; finals.update({2016: 52.5, 2020: 47.9})
pv_rows = []
for y in sorted(IN_POWER):
    f = finals.get(y, float(last1.pollyvote[y]) if y in last1.index else None); r = held(y)
    lead = 'in' if f > 50 else 'out'; pv_won = 'in' if r > 50 else 'out'; kept = bool(took[y])
    pv_rows.append({'year': y, 'kind': 'published' if y >= 2004 else 'afterward', 'party': IN_POWER[y], 'nominee': NOMINEES[y][0], 'other': NOMINEES[y][1],
                    'forecast': round(f, 2), 'result': round(r, 2), 'miss': round(f - r, 2),
                    'toward': ('D' if (f - r > 0) == (IN_POWER[y] == 'D') else 'R') if abs(f - r) >= 0.05 else None,
                    'popular': lead == pv_won, 'presidency': (lead == 'in') == kept})
real = [x for x in pv_rows if x['kind'] == 'published']
BOTH = (2004, 2008, 2012, 2024); KINDS = ['pollyvote', 'citizens', 'markets', 'polls', 'models', 'experts']
def kind_miss(k):
    g = pv[pv.year.isin(BOTH)].dropna(subset=[k]).copy(); g['err'] = (g[k] - g.year.map(held)).abs()
    assert sorted(g.year.unique()) == list(BOTH) and g.groupby('year').size().min() >= 95, k
    return {'kind': k, 'last': round(float(g[g.days == 1].err.mean()), 2), 'days100': round(float(g.groupby('year').err.mean().mean()), 2),
            'by_year': {str(y): {'forecast': round(float(gy[gy.days == 1][k].iloc[0]), 2), 'miss': round(float(gy[gy.days == 1][k].iloc[0] - held(y)), 2)} for y, gy in g.groupby('year')}}
kinds = [kind_miss(k) for k in KINDS]
n24 = pv[(pv.year == 2024) & (pv.days == 1)].iloc[0]
out['pollyvote'] = {'years': pv_rows, 'n': len(real), 'miss': round(float(np.mean([abs(x['miss']) for x in real])), 2), 'popular': sum(x['popular'] for x in real), 'presidency': sum(x['presidency'] for x in real),
                    'afterward_miss': round(float(np.mean([abs(x['miss']) for x in pv_rows if x['kind'] == 'afterward'])), 2), 'kinds': kinds, 'both': list(BOTH),
                    'parts_2024': {k: round(float(n24[k]), 2) for k in ('polls', 'expectations', 'models', 'naive', 'markets', 'experts', 'citizens')}, 'result_2024': round(held(2024), 2),
                    'four_part_2012': round(float(last1.pollyvote[2012]), 2)}
P = out['pollyvote']; K = {x['kind']: x for x in kinds}
assert P['n'] == 6 and P['popular'] == 5 and P['presidency'] == 4 and 0.7 < P['miss'] < 0.9, P
assert [x['year'] for x in real if not x['presidency']] == [2016, 2024] and [x['year'] for x in real if not x['popular']] == [2024]
assert all(K['pollyvote'][m] < K[k][m] for k in ('markets', 'polls', 'models', 'experts') for m in ('last', 'days100')), 'the page says the average beat each of the four kinds it was made from'
assert all(K['citizens'][m] < K['pollyvote'][m] for m in ('last', 'days100')), 'the page says voters asked who will win did better still'
q = P['parts_2024']                                  # the page: three of four parts had Harris ahead, the naive one and the voters leaned to Trump
assert min(q, key=lambda k: abs(q[k] - P['result_2024'])) == 'citizens' and max(q['naive'], q['citizens']) < 50 < min(q[k] for k in ('polls', 'expectations', 'models', 'markets', 'experts'))

# 9 The stock market. Sam Stovall's rule (CFRA Research): if the S&P 500 rises from the end of July to the end of October,
# the party in the White House keeps it; if it falls, that party loses. data/stocks.csv holds the closes on the last trading
# day of July and of October in each election year (S&P Dow Jones Indices, as Yahoo Finance publishes them; before March 1957
# the index's 90-stock forerunner). Scored against the winner of the Electoral College, as everywhere on this site, and set
# beside the president's net approval in June from the approval study's table, read the same way: above zero for his party.
sx = pd.read_csv('data/stocks.csv').merge(t[['year', 'juneapp', 'incvote', 'deminc']], on='year', how='left')
assert sx.juneapp.notna().all() and list(sx.year) == list(range(1948, 2025, 4)), 'every election from 1948 has its closes and its June approval'
kept_ = {**took, 1948: 1}; nom_ = {**NOMINEES, 1948: ('Truman', 'Dewey')}
sx_rows = []
for r in sx.itertuples():
    y = int(r.year); ch = 100 * (r.october_close / r.july_close - 1); kept = bool(kept_[y]); up = ch > 0; app = r.juneapp > 0
    sx_rows.append({'year': y, 'party': 'D' if r.deminc else 'R', 'nominee': nom_[y][0], 'other': nom_[y][1],
                    'july': [r.july_date, round(float(r.july_close), 2)], 'october': [r.october_date, round(float(r.october_close), 2)],
                    'change': round(float(ch), 2), 'net': int(r.juneapp), 'kept': kept, 'popular': bool(r.incvote > 50),
                    'stocks_right': up == kept, 'approval_right': app == kept, 'agree': up == app})
agree = [x for x in sx_rows if x['agree']]; split = [x for x in sx_rows if not x['agree']]
out['stocks'] = {'years': sx_rows, 'n': len(sx_rows), 'right': sum(x['stocks_right'] for x in sx_rows), 'missed': [x['year'] for x in sx_rows if not x['stocks_right']],
                 'approval_right': sum(x['approval_right'] for x in sx_rows), 'agree': {'n': len(agree), 'right': sum(x['stocks_right'] for x in agree)},
                 'split': {'n': len(split), 'stocks': [x['year'] for x in split if x['stocks_right']], 'approval': [x['year'] for x in split if x['approval_right']]},
                 'up_under': [{'year': x['year'], 'net': x['net'], 'kept': x['kept']} for x in sx_rows if x['change'] > 0 and x['net'] < 0],
                 'flat': [x['year'] for x in sx_rows if abs(x['change']) < 0.25]}
S_ = out['stocks']                                     # what the page says, checked
assert S_['n'] == 20 and S_['right'] == 16 and S_['missed'] == [1956, 1968, 1980, 2024] and S_['approval_right'] == 14, S_['missed']
assert S_['agree'] == {'n': 10, 'right': 10} and S_['split']['stocks'] == [1948, 1960, 1976, 2000, 2004, 2016] and S_['split']['approval'] == S_['missed']
assert [x['year'] for x in S_['up_under'] if x['kept']] == [1948, 2004] and max(x['net'] for x in S_['up_under'] if not x['kept']) < min(x['net'] for x in S_['up_under'] if x['kept'])
assert S_['flat'] == [2000, 2020] and all(not x['kept'] for x in sx_rows if x['year'] in S_['flat']) and [x['year'] for x in sx_rows if x['kept'] != x['popular']] == [2000, 2016]
assert [round(x['change'], 1) for x in sx_rows if x['year'] in (1956, 2024)] == [-7.7, 3.3], 'as CFRA reported them'

# 10 Special elections to the House (data/specials/specials.csv, made by tools/make_specials.py and read by specials.py's
# rules: the last round with a Democrat and a Republican as its two leading candidates, the district's lean as Cook
# published it for the lines in use). What each special points to: the Democratic share less the lean. Each election's
# specials (those held after the November election before it, and before its own day) averaged with equal weight, against
# the national House vote (data/senate/national_fundamentals.csv, two-party). Beside them: the House vote last time, and the
# forecast from the president's approval and the midterm that the Senate model tests, fitted only on the elections before
# each one, in June and a year out (data/senate/national_ideas.json, rolling origin; its errors are the president's party's).
import specials as SPC
sp = pd.read_csv('data/specials/specials.csv', parse_dates=['date'])
nf = pd.read_csv('data/senate/national_fundamentals.csv').set_index('year')
ideas = json.load(open('data/senate/national_ideas.json'))['errors_by_year']
on_time = sp[sp.left_out != 'held with the November election'].copy()
used = on_time[on_time.left_out.isna()].copy()
used['days'] = [(pd.Timestamp(SPC.general(int(c))) - d).days for c, d in zip(used.cycle, used.date)]
dem_err = lambda y, when: ideas[f'{when}|approval, midterm'][str(y)] * (1 if nf.pres_party[y] == 'D' else -1)     # forecast less result, the Democrats' side
sp_cycles = []
for c, g in used.groupby('cycle'):
    c = int(c); res, last = float(nf.house_vote_dem[c]), float(nf.house_vote_dem[c - 2])
    june = g[g.date < pd.Timestamp(f'{c}-06-01')]; year = g[g.days >= 365]; held = on_time[on_time.cycle == c]
    sp_cycles.append({'year': c, 'pres': nf.pres_party[c], 'n': int(len(g)), 'mean': round(float(g.points.mean()), 2), 'median': round(float(g.points.median()), 2),
                      'result': round(res, 2), 'last': round(last, 2), 'miss': round(float(g.points.mean()) - res, 2),
                      'june': round(float(june.points.mean()), 2) if len(june) else None, 'n_june': int(len(june)),
                      'year_out': round(float(year.points.mean()), 2) if len(year) else None, 'n_year_out': int(len(year)),
                      'approval': round(res + dem_err(c, 'june'), 2), 'approval_year': round(res + dem_err(c, 'year'), 2),
                      'held': int(len(held)), 'left_out': int(held.left_out.notna().sum()),
                      'to_d': int(((held.held_by == 'R') & (held.won_by == 'D')).sum()), 'to_r': int(((held.held_by == 'D') & (held.won_by == 'R')).sum())})
SC = pd.DataFrame(sp_cycles).set_index('year')
def sp_score(f, years=None):
    q = SC if years is None else SC.loc[[y for y in years if y in SC.index]]
    q = q[q[f].notna()]; e = q[f] - q.result
    return {'n': int(len(q)), 'miss': round(float(e.abs().mean()), 2), 'signed': round(float(e.mean()), 2), 'winner': int(((q[f] > 50) == (q.result > 50)).sum())}
blend = lambda w, base='approval', sp_col='june': SC[base].where(SC[sp_col].isna(), w * SC[sp_col] + (1 - w) * SC[base])
SC['blend10'], SC['blend25'] = blend(0.1), blend(0.25)
recent = [y for y in SC.index if y >= 2018]
scores = {k: sp_score(k) for k in ('mean', 'june', 'year_out', 'last', 'approval', 'approval_year', 'blend10', 'blend25')}
scores_recent = {k: sp_score(k, recent) for k in ('mean', 'june', 'last', 'approval', 'blend10', 'blend25')}
out_party = [(r.mean - r.result) * (1 if r.pres == 'R' else -1) for r in SC.itertuples()]      # toward the party out of the White House
sp_rows = [{'date': d.strftime('%Y-%m-%d'), 'cycle': int(r.cycle), 'name': r.name, 'held_by': r.held_by, 'won_by': r.won_by,
            **({'share': round(float(r.share), 2), 'dem': r.dem, 'rep': r.rep, 'round': r.round, 'points': round(float(r.points), 2)} if pd.isna(r.left_out) else {'left_out': r.left_out}),
            **({'lean': float(r.lean)} if pd.notna(r.lean) else {}), 'old_lines': bool(r.redrawn)} for d, r in zip(on_time.date, on_time.itertuples())]
out['specials'] = {'cycles': SC.reset_index().replace({np.nan: None}).to_dict('records'), 'specials': sp_rows, 'scores': scores, 'recent': scores_recent,
                   'n': int(len(used)), 'held': int(len(on_time)), 'same_day': int((sp.left_out == 'held with the November election').sum()),
                   'left_out': int(on_time.left_out.notna().sum()), 'first': int(SC.index.min()), 'last': int(SC.index.max()), 'first_special': on_time.date.min().strftime('%Y-%m-%d'),
                   'out_party': {'toward': int(sum(x > 0 for x in out_party)), 'n': len(out_party)},
                   'lean_pages': sorted(int(x) for x in used.lean_page.unique())}
Q = out['specials']; s_ = Q['scores']; C_ = {c['year']: c for c in Q['cycles']}
# what the page says, checked
assert Q['n'] == 99 and Q['first'] == 1998 and Q['last'] == 2026 and len(Q['cycles']) == 15, (Q['n'], Q['first'], Q['last'])
assert s_['mean']['winner'] == 9 and s_['approval']['winner'] == 12 and s_['last']['winner'] == 7, 'the tiles: the winner of the House vote, 9, 12 and 7 of 15'
assert 3.3 <= s_['mean']['miss'] <= 3.7 and 1.4 <= s_['approval']['miss'] <= 1.7 and abs(s_['last']['miss'] - s_['mean']['miss']) < 0.5, 'the specials miss by about 3.5, approval by about 1.5, last time by about as much as the specials'
assert s_['blend10']['miss'] > s_['approval']['miss'] and s_['blend25']['miss'] > s_['blend10']['miss'], 'the page says any weight on the specials made the long record worse'
assert Q['recent']['blend25']['miss'] < Q['recent']['approval']['miss'], 'and that since 2018 a quarter on the specials would have helped'
assert min(C_, key=lambda y: abs(C_[y]['miss'])) == 2026 and max(C_, key=lambda y: abs(C_[y]['miss'])) == 2004, 'closest in 2026, furthest in 2004'
assert C_[2026]['to_d'] + C_[2026]['to_r'] == 0 and C_[2026]['held'] >= 10, 'no seat changed party in a special before 2026'
assert Q['out_party']['toward'] == 7, 'no steady lean toward the party out of the White House'
print('specials', {k: v for k, v in Q.items() if k not in ('cycles', 'specials')}, [(c['year'], c['n'], c['mean'], c['result'], c['miss']) for c in Q['cycles']])

# 11 The early leaders in the nomination races (data/frontrunners/polls.csv, made by tools/make_frontrunners.py and read by
# frontrunners.py's rules): in each open race since 1972, who led the national polls a year before the first contest (polls
# that ended 300 to 420 days before it), six months before (120 to 240) and on its eve (the last 45 days), and whether that
# candidate was the party's nominee. A leader who never ran counts as one who did not win.
import frontrunners as FR
fr_polls = FR.record()
fr_names = {r: {k: FR.DISPLAY.get(n, n) for p in ps for k, n in p['names'].items()} for r, ps in fr_polls.items()}
fr_rows = []
for (y, party), (nom, first) in sorted(FR.RACES.items()):
    ps, nm = fr_polls.get((y, party), []), fr_names.get((y, party), {})
    row = {'year': y, 'party': party, 'nominee': nom, 'nominee_name': nm.get(nom, nom), 'first': first, 'polls': len(ps), 'stages': {}}
    for k, st in FR.stages(ps, first).items():
        if st['leader'] is None: row['stages'][k] = {'n': 0}; continue
        ranked = [c for m, c in sorted(((m, c) for c, (m, n) in st['means'].items() if n > st['n'] / 2), reverse=True)]
        row['stages'][k] = {'n': st['n'], 'leader': st['leader'], 'name': nm.get(st['leader'], st['leader']), 'share': round(st['share'], 1),
                            'second': st['second'], 'second_name': nm.get(st['second'], st['second']), 'second_share': None if st['second'] is None else round(st['second_share'], 1),
                            'lead': None if st['lead'] is None else round(st['lead'], 1), 'won': st['leader'] == nom,
                            'nominee_rank': ranked.index(nom) + 1 if nom in ranked else None, 'nominee_share': round(st['means'][nom][0], 1) if nom in st['means'] else None}
    fr_rows.append(row)
def fr_count(rows, stage, test=lambda s: True):
    got = [(r, r['stages'][stage]) for r in rows if r['stages'][stage]['n'] and test(r['stages'][stage])]
    return {'n': len(got), 'won': sum(s['won'] for r, s in got), 'lost': [f"{r['year']} {r['party']}" for r, s in got if not s['won']]}
FRS = {k: {'all': fr_count(fr_rows, k), 'D': fr_count([r for r in fr_rows if r['party'] == 'D'], k), 'R': fr_count([r for r in fr_rows if r['party'] == 'R'], k),
           'share40': fr_count(fr_rows, k, lambda s: s['share'] >= 40), 'share30': fr_count(fr_rows, k, lambda s: 30 <= s['share'] < 40), 'share_under30': fr_count(fr_rows, k, lambda s: s['share'] < 30),
           'lead_under5': fr_count(fr_rows, k, lambda s: s['lead'] < 5),
           'nominee_first': sum(1 for r in fr_rows if r['stages'][k]['n'] and r['stages'][k]['nominee_rank'] == 1),
           'nominee_second': sum(1 for r in fr_rows if r['stages'][k]['n'] and r['stages'][k]['nominee_rank'] == 2),
           'nominee_lower': sum(1 for r in fr_rows if r['stages'][k]['n'] and (r['stages'][k]['nominee_rank'] or 0) > 2),
           'nominee_unlisted': sum(1 for r in fr_rows if r['stages'][k]['n'] and r['stages'][k]['nominee_rank'] is None)} for k in FR.STAGES}
extra_n = sum(len(v) for v in FR.extra_polls().values())
out['frontrunners'] = {'races': fr_rows, 'stages': FRS, 'windows': {k: list(v) for k, v in FR.STAGES.items()}, 'n_races': len(fr_rows), 'polls': sum(r['polls'] for r in fr_rows),
                       'extra_polls': extra_n, 'first': min(r['year'] for r in fr_rows), 'last': max(r['year'] for r in fr_rows),
                       'gaps': [f"{r['year']} {r['party']} {k}" for r in fr_rows for k in FR.STAGES if not r['stages'][k]['n']]}
F_ = out['frontrunners']['stages']; Y_ = F_['year']
# what the page says, checked
assert len(fr_rows) == 18 and out['frontrunners']['gaps'] == ['1992 D year', '1996 R six'], out['frontrunners']['gaps']
assert Y_['all']['n'] == 17 and Y_['all']['won'] == 10 and F_['six']['all']['won'] == 9 and F_['eve']['all']['n'] == 18 and F_['eve']['all']['won'] == 11, 'the tiles: 10 of 17 a year out, 9 of 17 at six months, 11 of 18 on the eve'
assert (Y_['share40']['n'], Y_['share40']['won'], Y_['share30']['n'], Y_['share30']['won'], Y_['share_under30']['n'], Y_['share_under30']['won']) == (7, 7, 5, 2, 5, 1), 'every leader at 40% or more won; 2 of 5 at 30 to 40; 1 of 5 under 30'
assert (Y_['D']['won'], Y_['D']['n'], Y_['R']['won'], Y_['R']['n']) == (4, 9, 6, 8), 'Democrats 4 of 9, Republicans 6 of 8'
assert F_['eve']['share40']['n'] == F_['eve']['share40']['won'] == 7 and F_['eve']['share_under30']['won'] == 1, 'on the eve too every leader at 40% or more won, and 1 under 30%'
assert Y_['nominee_first'] == 10 and Y_['nominee_second'] == 3 and Y_['nominee_unlisted'] == 2, 'a year out the nominee led in 10, was second in 3 and was in too few polls to rank in 2'
print('frontrunners', {k: {kk: (vv['won'], vv['n']) if isinstance(vv, dict) else vv for kk, vv in v.items()} for k, v in F_.items()}, out['frontrunners']['polls'], 'polls', out['frontrunners']['gaps'])
# 12 Issues and leaders: Andreas Graefe's model (issues.py has its equation and the data's sources). First his model's own
# record: from 1992 to 2008 worked out here for each election from the ones before it, with his scores for the day before
# the vote (data/issues/scores.csv); from 2012 as he published it, beside the polling average of the same day
# (data/issues/published.csv; his table sets the 2020 polls, Trump's share, against Biden's result, so the polls' miss is worked
# out here). Then Gallup's question of which party would better handle the most important problem, at different distances
# from every election since 1948: how often the party ahead on it took the White House, and what the 2028 estimate's own
# equation would have missed by, with the polls given their full weight, none, and the weight they get.
import issues as ISU
is_polls = ISU.gallup(); POWER = {int(r.year): 'D' if r.deminc else 'R' for r in t.itertuples()}
is_v = {y: (float(nat2[y]) if POWER[y] == 'D' else 100 - float(nat2[y])) if y in nat2.index else float(t.incvote[t.year == y].iloc[0]) for y in POWER}
sc = pd.read_csv('data/issues/scores.csv'); sc['v'] = sc.year.map(is_v); pb = pd.read_csv('data/issues/published.csv').set_index('year')
is_rows = []
for y in range(1992, 2025, 4):
    if y in pb.index: f, kind, days, polls = float(pb.forecast[y]), 'published', (ISU.election(y) - pd.Timestamp(pb.date[y]).date()).days, float(pb.polls[y])
    else:
        p, q = sc[sc.year < y], sc[sc.year == y].iloc[0]; polls, kind, days = None, 'afterward', 1
        f = float(np.linalg.lstsq(np.column_stack([np.ones(len(p)), p.issues, p.leaders]), p.v, rcond=None)[0] @ [1, q.issues, q.leaders])
    v = is_v[y]; kept = bool(kept_[y])
    is_rows.append({'year': y, 'party': POWER[y], 'nominee': nom_[y][0], 'other': nom_[y][1], 'kind': kind, 'days': days, 'forecast': round(f, 2), 'result': round(v, 2), 'miss': round(f - v, 2),
                    'toward': ('D' if (f > v) == (POWER[y] == 'D') else 'R') if abs(f - v) >= 0.05 else None, 'popular': (f > 50) == (v > 50), 'presidency': (f > 50) == kept,
                    'polls': None if polls is None else round(polls, 2), 'polls_miss': None if polls is None else round(polls - v, 2)})
IS_DAYS = (700, 500, 365, 300, 200, 100, 60, 30, 1); is_dist = []; is_open = [y for y in ISU.OPEN]
sat = float(sc.leaders[~sc.year.isin(is_open)].mean()); opened = float(sc.leaders[sc.year.isin(is_open)].mean())       # the party in power's average score as leader, with a sitting president running and without
for d in IS_DAYS:
    got = {y: ISU.before(y, d, POWER[y], is_polls)[0] for y in POWER}; got = {y: x for y, x in got.items() if x is not None and abs(x - 50) > 1e-9}
    e = {k: [] for k in ('full', 'none', 'faded')}
    for y, x in got.items():
        like = [is_v[z] for z in is_v if (z in is_open) == (y in is_open) and z != y]; base = sum(like) / len(like)
        full = ISU.now(x, ISU.EVEN if y in is_open else sat)
        for k, w in (('full', 1.0), ('none', 0.0), ('faded', ISU.weight(d))): e[k].append(base + w * (full - base) - is_v[y])
    is_dist.append({'days': d, 'n': len(got), 'won': sum((x > 50) == bool(kept_[y]) for y, x in got.items()), 'missed': [y for y, x in got.items() if (x > 50) != bool(kept_[y])],
                    'popular': sum((x > 50) == (is_v[y] > 50) for y, x in got.items()), 'without': [y for y in POWER if y not in got],
                    'corr': round(float(np.corrcoef(list(got.values()), [is_v[y] for y in got])[0, 1]), 2), **{k: round(float(np.mean(np.abs(v))), 3) for k, v in e.items()}})
is_base, is_half = ISU.start(); pub_rows = [r for r in is_rows if r['kind'] == 'published']; miss = lambda rows, k='miss': round(float(np.mean([abs(r[k]) for r in rows])), 3)
out['issues'] = {'years': is_rows, 'n': len(is_rows), 'miss': miss(is_rows), 'popular': sum(r['popular'] for r in is_rows), 'presidency': sum(r['presidency'] for r in is_rows),
                 'published': {'n': len(pub_rows), 'miss': miss(pub_rows), 'polls_miss': miss(pub_rows, 'polls_miss'), 'closer': sum(abs(r['miss']) < abs(r['polls_miss']) for r in pub_rows)},
                 'by_days': is_dist, 'explained': list(ISU.EXPLAINED), 'first': min(POWER), 'open': {'n': len(is_open), 'mean': round(is_base, 2), 'leaders': round(opened, 1), 'low': round(min(is_v[y] for y in is_open), 1), 'high': round(max(is_v[y] for y in is_open), 1)}}
# and whether it would make the forecast better (issues_test.py, which writes data/issues_test.json): first a quarter of the
# national number given to the best guess at every distance, and to a plain 50-50 in its place (tested, not adopted); then the
# issues alone, out of the structural models' part, with a share that grows over the last hundred days (adopted)
is_t = json.load(open('data/issues_test.json')); is_avg = lambda v: round(float(np.mean(list(v.values()))), 3); is_m, is_l, is_r = is_t['main'], is_t['longer'], is_t['main']['runs']
out['issues']['in_forecast'] = {'share': 25, 'n': len(is_m['by_year']), 'first': min(int(y) for y in is_m['by_year']), 'without': is_avg(is_m['national']['0%']), 'with': is_avg(is_m['national']['25%']), 'even': is_avg(is_m['even']['25%']), 'lean': is_avg(is_m['lean']),
                                'called': [{d: x['called'] for d, x in is_r[k]['by_days'].items()} for k in ('as it is', 'best guess 25%')], 'p_winner': [is_r[k]['p_winner'] for k in ('as it is', 'best guess 25%')],
                                'longer': {'n': is_l['n'], 'first': is_l['first'], 'without': is_l['average']['0%'], 'with': is_l['average']['25%'], 'closer': is_l['closer_elections_at_25'], 'further': is_l['further_elections_at_25']},
                                'late': {'closer': is_m['late']['closer'], 'further': is_m['late']['further'], 'longer': {k: is_l['late'][k] for k in ('without', 'with', 'even', 'closer', 'further')}}}
is_s = is_t['shift']; is_k = ('without', 'with', 'even', 'closer', 'further')
out['issues']['shift'] = {'full': is_s['full'], 'start': is_s['start'], 'whole': is_s['whole'], 'called': [is_s['backtest'][k]['late']['called'] for k in ('without', 'with')],
                          **{r: {'first': is_s[r]['first'], 'n': is_s[r]['n'], 'read': is_s[r]['with_a_reading'], 'picked': is_s[r]['picked'], **{w: {k: is_s[r][w][k] for k in is_k} for w in ('late', 'mid', 'all')}} for r in ('main', 'simple', 'longer')}}
W_ = out['issues']; D_ = {x['days']: x for x in is_dist}
# what the page says, checked
assert W_['n'] == W_['popular'] == 9 and W_['presidency'] == 7 and [r['year'] for r in is_rows if not r['presidency']] == [2000, 2016] and 0.85 <= W_['miss'] < 0.95, 'the tile: 0.9 points; the winner of the vote nine times of nine, the presidency seven, all but 2000 and 2016'
assert W_['published']['n'] == W_['published']['closer'] == 4 and W_['published']['miss'] < 0.6 * W_['published']['polls_miss'], 'closer than the polls of the same day all four times, by nearly half or more'
assert (D_[1]['won'], D_[1]['n'], D_[1]['missed'], D_[1]['without']) == (18, 19, [1948], [2000]) and (D_[700]['won'], D_[700]['n']) == (8, 19), 'the tiles: 18 of 19 just before the vote, all but 1948; 8 of 19 two years before'
assert all(D_[d]['won'] / D_[d]['n'] <= 0.6 for d in (700, 500, 365, 300, 200)) and D_[30]['won'] == 17 and max(abs(D_[d]['corr']) for d in (700, 500, 365, 300)) < 0.2, 'no better than a coin flip until the last months'
assert D_[700]['full'] > D_[700]['none'] and D_[30]['faded'] < D_[30]['none'] - 0.8 and all(x['faded'] <= x['none'] + 0.005 for x in is_dist), 'full weight two years out makes the misses bigger; the weight they get never does'
slope = (ISU.EVE[1] - ISU.HUNDRED[1]) / 99; assert 280 < 1 + ISU.EVE[1] / slope < 300, 'his weight for the issues, carried on in a straight line, reaches zero about 290 days out'
assert abs(opened - 49.3) < 0.1 and abs(1.4 * float(np.sqrt(np.mean([r['miss'] ** 2 for r in is_rows]))) - ISU.EVE_HALF) < 0.1 and set(is_open) == {x['year'] for x in lk_open}, 'the even leaders, the last range and the elections without a sitting president'
f_ = W_['in_forecast']
assert f_['n'] == 5 and f_['with'] < f_['even'] < f_['without'] and (f_['without'] - f_['even']) > 0.5 * (f_['without'] - f_['with']), 'closer on the vote since 2008, and most of it from a plain 50-50 too'
assert f_['called'][0] == f_['called'][1] and set(f_['called'][0].values()) == {4} and abs(f_['p_winner'][0] - f_['p_winner'][1]) < 0.01 and f_['lean'] > 0.3, 'no more winners called: four of five at every distance either way'
assert f_['longer']['n'] == 13 and abs(f_['longer']['with'] - f_['longer']['without']) < 0.1 and f_['longer']['closer'] <= f_['longer']['further'], 'no difference over the longer record'
assert (f_['late']['closer'], f_['late']['further']) == (5, 0) and f_['late']['longer']['with'] < f_['late']['longer']['without'] and abs(f_['late']['longer']['with'] - f_['late']['longer']['even']) < 0.05, 'the last two weeks: closer in all five, but over the longer record no more than a plain 50-50 gives'
h_ = W_['shift']; h2 = {r: h_[r]['late'] for r in ('main', 'simple', 'longer')}
assert (h2['main']['closer'], h2['main']['further'], h_['main']['n']) == (5, 0, 5) and (h2['simple']['closer'], h2['simple']['further'], h_['simple']['read']) == (7, 1, 8) and (h2['longer']['closer'], h2['longer']['further'], h_['longer']['read']) == (10, 2, 12), 'a growing share: closer in all five, 7 of 8 and 10 of 12'
assert all(x['with'] < x['without'] - 0.2 for x in h2.values()) and h2['main']['even'] > h2['main']['without'] - 0.05 and all(abs(h2[r]['even'] - h2[r]['with']) < 0.07 for r in ('simple', 'longer')), 'the last two weeks: a gain in each record; a plain 50-50 gives next to none of it in the main one and about as much in the longer ones'
assert all(h_[r]['all']['with'] < h_[r]['all']['even'] - 0.15 for r in h2), 'with all of the models\' part handed over, the issues beat a plain 50-50 in every record'
assert all(v['late'] < is_s['main']['late']['without'] for v in is_s['main']['ways'].values()) and h_['main']['all']['with'] < h2['main']['with'] and h_['main']['all']['closer'] == 4, 'every way tried brought the last two weeks down; all of the part did best on average and was closer in four'
assert h_['called'][0] == h_['called'][1] and round(h_['whole']['main']['with'], 2) >= round(h_['whole']['main']['without'], 2) and h_['whole']['simple']['with'] > h_['whole']['simple']['without'], 'no more winners called; with the leaders in, no gain'
print('issues', {k: v for k, v in W_.items() if k not in ('years', 'by_days')}, [(r['year'], r['forecast'], r['result'], r['miss'], r['polls_miss']) for r in is_rows], [(x['days'], x['won'], x['n'], x['full'], x['none'], x['faded'], x['corr']) for x in is_dist])
json.dump(out, open('data/research.json', 'w'), indent=1)
print('stocks', {k: v for k, v in S_.items() if k != 'years'}, [(x['year'], x['change'], x['net'], x['kept']) for x in sx_rows])
print('pollyvote', {k: v for k, v in P.items() if k not in ('years', 'kinds')}, [(x['year'], x['forecast'], x['result'], x['miss']) for x in pv_rows], [(x['kind'], x['last'], x['days100']) for x in kinds])
print('lichtman', out['lichtman']['right'], 'of', out['lichtman']['n'], 'missed', out['lichtman']['missed'], 'true', out['lichtman']['true'], 'open', out['lichtman']['true_open'])
print('tilt', [(x['year'], x['state'], x['tilt']) for x in tilt], out['tilt']['toward_rep'], out['tilt']['toward_dem'], out['tilt']['typical'])
print('approval', {k: v for k, v in out['approval'].items() if k != 'points'})
print('movers', out['movers']['states'][:5], out['movers']['states'][-5:], out['movers']['toward_rep'], out['movers']['toward_dem'], out['movers']['close'], out['movers']['persist'], out['movers']['persist_1976'])
print('together', out['together'])
print('primary', {k: v for k, v in out['primary'].items() if k not in ('points', 'published')})
