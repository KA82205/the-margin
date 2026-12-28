"""Would Issues and Leaders make The Margin's forecast better? Writes data/issues_test.json. The forecast does not read it.

Two questions, in the order they were asked.

1. A steady share, at every distance from the election (December 23, 2026). Not adopted. The model is given a share of the national number, beside what the forecast already uses (the polls, the approval equation,
the approval-and-economy model and, once it counts, the long-range model), and every forecast is scored against the result.
The shares are tried (10, 20, 25, 33 and 50 percent), not fitted, and everything it is made from comes from before the day of
the forecast. Three tests:

    main       The Margin's own back-test (backtest.py), 2008 to 2024, at ten distances from the election, with the best guess
               the Research tab makes for 2028 (issues.py: which party would better handle the issues, the leaders at their
               usual score, counted over the last 300 days). Its equation is fitted for each election on Graefe's scores for
               the elections before it.
    last_day   the same back-test the day before the vote, with Graefe's whole model, the leaders measured: his last published
               forecast (2012, 2016, 2020 and 2024) and, for 2008, the one worked out from the elections before it.
    longer     the national vote alone, 1976 to 2024: the polling average and the approval equation mixed as the forecast mixes
               them, with the same best guess, and for the last day of 1992 to 2024 with the whole model. Here the best guess uses
               the weights Graefe published in 2025, fitted on these same elections: a head start for it, not for the forecast.

Two checks on the first. The same share is given to a plain 50-50 (`even`), which knows nothing of any poll: what that gains
too is the forecast being pulled toward the middle, not the issues telling it something. And the best guess is put where the
site puts every other model, as one more equal part of the starting point (`equal_part`), whose weight falls as the polls'
rises. `late` is the last two weeks on their own (14, 7 and 1 days), when the issues tell the most: each election's average miss
with a quarter of the number given to the best guess, against the forecast as it is. Misses are in points of the two-party vote.

What the best guess is made of (counted over the last 300 days, readings of the last 90, its starting point) was chosen on a record
that includes these elections, so what it gains here is if anything too much.

2. A share that grows as the vote nears, out of what the approval equation and Tipping Point's models count for and never out
of the polls' (December 28, 2026; `shift` in the file). Adopted: model.SET['issues_weight'], model.issues_share. What gets the
share is not the best guess above but the issues as they stand on the day, as if the vote were held then, with the leaders at
their usual score (issues.past). Three records:

    main       The Margin's own national number, 2008 to 2024
    simple     the polling average and the approval equation, mixed as the forecast mixes them, 1992 to 2024; like the first,
               with nothing taken from the election being forecast or any later one
    longer     the same back to 1976, with Graefe's equation fitted to all the other elections (there are too few before 1992)

Nine ways of growing the share were tried (GROW: the share of the models' part on the last day, and how many days out it starts).
The misses are averaged over the last two weeks (14, 7 and 1 days) and over 90, 60 and 30 days, election by election, beside the
same with a plain 50-50 in the issues' place. `whole` is his whole model, the leaders measured, which can only be had for the
last day. `picked` chooses among the nine for each election from the others alone, over the last 90 days.

    python issues_test.py
"""
import json
import numpy as np, pandas as pd
import backtest as B, fundamentals as F, issues as I, model as M, timeline as T

DAYS = [250, 200, 150] + B.DAYS
SHARES = (0.1, 0.2, 0.25, 1 / 3, 0.5)
LATE = (14, 7, 1)
RUN = (0.25, 0.5)                    # the shares put through the whole simulation; the national miss is worked out for all
MID = (90, 60, 30)
GROW = [(0.5, 30), (1.0, 30), (0.5, 60), (1.0, 60), (0.5, 100), (1.0, 100), (0.25, 300), (0.5, 300), (1.0, 300)]


def remember(fn):
    """Error sizes and poll weights are the same at every distance of an election: worked out once."""
    held = {}
    def get(y, *a):
        if y not in held: held[y] = fn(y, *a)
        return held[y]
    return get


def guess(year, days, V, party, scores, polls, fitted=None):
    """The Democratic share the best guess gave so many days before an election; None if no poll was in hand."""
    x = I.before(year, days, party[year], polls)[0]
    if x is None: return None
    past = scores[scores.year < year]; sat = past.leaders[~past.year.isin(list(I.OPEN))]
    c = fitted or np.linalg.lstsq(np.column_stack([np.ones(len(past)), past.issues, past.leaders]), past.year.map(V), rcond=None)[0]
    leaders = I.EVEN if year in I.OPEN else float((sat if len(sat) else scores.leaders[~scores.year.isin(list(I.OPEN))]).mean())
    like = [V[z] for z in V if z < year and (z in I.OPEN) == (year in I.OPEN)]; base = sum(like) / len(like)
    p = base + I.weight(days) * (float(c[0] + c[1] * x + c[2] * leaders) - base)
    return p if party[year] == 'D' else 100 - p


def late(rows):
    """rows: {election: [(miss as it is, with the best guess, with a plain 50-50) at each distance]}. The average over elections,
    and in how many the best guess came closer or further off."""
    m = {y: np.mean(v, axis=0) for y, v in rows.items()}; a = np.array(list(m.values()))
    return {'without': round(float(a[:, 0].mean()), 3), 'with': round(float(a[:, 1].mean()), 3), 'even': round(float(a[:, 2].mean()), 3), 'closer': int((a[:, 1] < a[:, 0] - 1e-9).sum()), 'further': int((a[:, 1] > a[:, 0] + 1e-9).sum()),
            'by_year': {int(y): [round(float(x), 3) for x in v] for y, v in m.items()}}


def grown(D, full, start, x='x'):
    """Each forecast's miss with the issues given a share of the models' part that grows from nothing, `start` days out, to
    `full` on the last day. D: year, days, w (the polls' weight), P (their average), A (the models), x (the issues), dem."""
    s = (full * (start - D.days) / (start - 1)).clip(lower=0) * D[x].notna()
    return D.w * D.P + (1 - D.w) * ((1 - s) * D.A + s * D[x].fillna(0)) - D.dem


def shifted(D, full, start, days):
    """The average over elections of the miss without the issues, with them, and with a plain 50-50 in their place."""
    D = D.assign(even=D.x.where(D.x.isna(), 50.0)); g = D[D.days.isin(days)]
    each = pd.DataFrame({k: grown(g, *a).abs() for k, a in (('a', (0, start)), ('b', (full, start)), ('c', (full, start, 'even')))}).groupby(g.year).mean()
    return {'without': round(float(each.a.mean()), 3), 'with': round(float(each.b.mean()), 3), 'even': round(float(each.c.mean()), 3), 'closer': int((each.b < each.a - 1e-9).sum()), 'further': int((each.b > each.a + 1e-9).sum()),
            'by_year': {int(y): [round(float(v), 3) for v in r] for y, r in zip(each.index, each.values)}}


def shift(D, full, start):
    """One record's answers: the way in use, handing over all of the models' part, every way tried, and the way each election
    would have been given by the others."""
    held = D[D.x.notna()]; way = lambda f, s: f'{f:.0%} from {s} days'
    each = {way(f, s): grown(D, f, s).abs()[D.days <= 90].groupby(D.year).mean() for f, s in GROW}; E = pd.DataFrame(each); none = grown(D, 0, 100).abs()[D.days <= 90].groupby(D.year).mean()
    picked = [float(E.loc[y, E.drop(index=y).mean().idxmin()]) for y in E.index]
    return {'first': int(D.year.min()), 'n': int(D.year.nunique()), 'with_a_reading': int(held.year.nunique()), 'late': shifted(D, full, start, LATE), 'mid': shifted(D, full, start, MID),
            'all': {k: v for k, v in shifted(D, 1.0, start, LATE).items() if k != 'by_year'}, 'ways': {way(f, s): {'late': shifted(D, f, s, LATE)['with'], 'mid': shifted(D, f, s, MID)['with']} for f, s in GROW},
            'picked': {'without': round(float(none.mean()), 3), 'with': round(float(np.mean(picked)), 3)}}


def main():
    M.error_tables, T.curves = remember(M.error_tables), remember(T.curves); full, start = M.SET['issues_weight']; M.SET['issues_weight'] = None      # the forecast as it was before the issues were in it
    t = F.table(); res = pd.read_csv('data/results.csv'); nat = res.groupby('year').nat2.first().to_dict(); polls = I.gallup()
    party = {int(r.year): 'D' if r.deminc else 'R' for r in t.itertuples()}
    V = {y: (nat[y] if party[y] == 'D' else 100 - nat[y]) if y in nat else float(t.incvote[t.year == y].iloc[0]) for y in party}      # the party in power's share
    dem = {y: V[y] if party[y] == 'D' else 100 - V[y] for y in V}
    scores = pd.read_csv('data/issues/scores.csv')
    pub = pd.read_csv('data/issues/published.csv').set_index('year').forecast; whole = {}                                               # Graefe's last forecasts, the Democrats' side
    for y in range(1992, 2025, 4):
        p, q = scores[scores.year < y], scores[scores.year == y]
        f = float(pub[y]) if y in pub.index else float(np.linalg.lstsq(np.column_stack([np.ones(len(p)), p.issues, p.leaders]), p.year.map(V), rcond=None)[0] @ [1, q.issues.iloc[0], q.leaders.iloc[0]])
        whole[y] = f if party[y] == 'D' else 100 - f

    # ---------------------------------------------------------------- the main model, 2008 to 2024
    real = M.forecast; add = {}
    def forecast(year, asof, polls_, res_, tables, fund, **kw):
        """The forecast with a share of its national number given to another figure. add: {'x': f(year, days), 'share': q}."""
        x = add['x'](year, max((pd.Timestamp(M.ELECTION[year]) - pd.Timestamp(asof)).days, 1)) if add else None
        if x is not None:
            keep = dict(M.SET); M.SET['sims'] = 10                         # the national number of the forecast as it is, without its simulation
            try: out, info = real(year, asof, polls_, res_, tables, fund, **kw)
            finally: M.SET.clear(); M.SET.update(keep)
            w, pn = info['poll_share'], info['national_polls'] if info['national_polls'] is not None else 0.0
            to = (1 - add['share']) * (w * pn + (1 - w) * fund[0]) + add['share'] * x
            fund = ((to - w * pn) / (1 - w), fund[1])
        return real(year, asof, polls_, res_, tables, fund, **kw)
    M.forecast = forecast
    memo = {(y, d): guess(y, d, V, party, scores, polls) for y in B.YEARS for d in DAYS}
    base = B.run(days=DAYS); runs = {'as it is': base}
    for q in RUN:
        add.update(x=lambda y, d: memo[(y, d)], share=q); runs[f'best guess {q:.0%}'] = B.run(days=DAYS); add.clear()
        add.update(x=lambda y, d: whole[y], share=q); runs[f'whole model {q:.0%}'] = B.run(days=[1]); add.clear()
    def score(R):
        p = R.p_winner.clip(1e-4, 1 - 1e-4)
        return {'national': round(float(R.national_error.abs().mean()), 3), 'state': round(float(R.state_mae.mean()), 3), 'p_winner': round(float(R.p_winner.mean()), 3), 'log_loss': round(float(-np.log(p).mean()), 3),
                'states': int(R.states_called.sum()), 'of': int(R.of.sum()), 'called': int(R.called.sum()), 'n': int(len(R))}
    by = lambda R, k: {int(y): round(float(v), 3) for y, v in zip(R.year, R[k])}
    out = {'days': DAYS, 'shares': [round(q, 3) for q in SHARES], 'main': {}, 'last_day': {}, 'longer': {}}
    main_ = {'runs': {k: {**score(R), 'by_days': {int(d): score(g) for d, g in R.groupby('days')}} for k, R in runs.items() if not k.startswith('whole')}}
    e0 = {(int(r.year), int(r.days)): float(r.national_error) for r in base.itertuples()}
    mix = lambda y, d, x, q: (1 - q) * e0[(y, d)] + q * (x - dem[y]) if x is not None else e0[(y, d)]
    main_['national'] = {f'{q:.0%}': {d: round(float(np.mean([abs(mix(y, d, memo[(y, d)], q)) for y in B.YEARS])), 3) for d in DAYS} for q in (0, *SHARES)}
    main_['even'] = {f'{q:.0%}': {d: round(float(np.mean([abs(mix(y, d, 50.0, q)) for y in B.YEARS])), 3) for d in DAYS} for q in (0, *SHARES)}
    all_polls = pd.read_csv('data/polls.csv', parse_dates=['end']); w0 = {(int(r.year), int(r.days)): float(r.poll_share) for r in base.itertuples()}
    part = lambda y, d: (1 - w0[(y, d)]) / (3 + M.long_range_weight(y, pd.Timestamp(M.ELECTION[y]) - pd.Timedelta(days=d), T.curves(y), all_polls, others=2)[0])      # its share as one more equal part of the starting point
    main_['equal_part'] = {'share': {d: round(float(np.mean([part(y, d) for y in B.YEARS])), 3) for d in DAYS}, 'national': {d: round(float(np.mean([abs(mix(y, d, memo[(y, d)], part(y, d))) for y in B.YEARS])), 3) for d in DAYS},
                           'by_year': {y: round(float(np.mean([abs(mix(y, d, memo[(y, d)], part(y, d))) for d in DAYS])), 3) for y in B.YEARS}}
    main_['lean'] = {y: round(float(np.mean([e0[(y, d)] for d in DAYS])), 3) for y in B.YEARS}                                         # the forecast's average miss toward the Democrats
    main_['late'] = late({y: [(abs(e0[(y, d)]), abs(mix(y, d, memo[(y, d)], 0.25)), abs(mix(y, d, 50.0, 0.25))) for d in LATE] for y in B.YEARS})
    main_['by_year'] = {y: {f'{q:.0%}': round(float(np.mean([abs(mix(y, d, memo[(y, d)], q)) for d in DAYS])), 3) for q in (0, *SHARES)} for y in B.YEARS}
    out['main'] = main_
    L = {'as it is': base[base.days == 1], **{k: R for k, R in runs.items() if k.startswith('whole')}}
    out['last_day'] = {'runs': {k: {**score(R), 'miss': by(R, 'national_error'), 'p_winner_by_year': by(R, 'p_winner')} for k, R in L.items()}, 'whole_model': {y: round(whole[y] - dem[y], 3) for y in B.YEARS},
                       'national': {f'{q:.0%}': round(float(np.mean([abs(mix(y, 1, whole[y], q)) for y in B.YEARS])), 3) for q in (0, *SHARES)}}
    M.forecast = real

    # ---------------------------------------------------------------- the national vote, 1976 to 2024
    tl = pd.read_csv('data/timeline.csv'); tl = tl[(tl.st == 'US') & (tl.cycle >= T.FIRST)]; curve = T.curves(2028)['national']
    prior = {y: (lambda f: f if party[y] == 'D' else 100 - f)(F.one(t, y)[1]) for y in sorted(tl.cycle.unique())}
    rows = []
    for r in tl.itertuples():
        y, d = int(r.cycle), int(r.days); w = float(M.curve(curve, d)); m = w * r.avg + (1 - w) * prior[y]
        rows.append({'year': y, 'days': d, 'mix': m, 'polls': r.avg, 'guess': guess(y, d, V, party, scores, polls, I.EVE), 'whole': whole.get(y) if d == 1 else None, 'dem': dem[y]})
    N = pd.DataFrame(rows)
    def shares(g, col):
        x = g[col].where(g[col].notna(), g['mix']).astype(float)
        return {f'{q:.0%}': round(float(((1 - q) * g['mix'] + q * x - g.dem).abs().mean()), 3) for q in (0, *SHARES)}
    better = lambda g, col, q: int((((1 - q) * g['mix'] + q * g[col] - g.dem).abs() < (g['mix'] - g.dem).abs()).sum())
    out['longer'] = {'first': int(N.year.min()), 'n': int(N.year.nunique()), 'by_days': {int(d): {**shares(g, 'guess'), 'with_a_reading': int(g.guess.notna().sum()), 'closer_at_25': better(g[g.guess.notna()], 'guess', 0.25)} for d, g in N.groupby('days')}}
    N['even'] = 50.0; mean = lambda col: {k: round(float(np.mean([shares(g, col)[k] for _, g in N.groupby('days')])), 3) for k in shares(N, col)}
    each = pd.DataFrame({y: {**shares(g, 'guess')} for y, g in N.groupby('year')}).T
    out['longer'].update(average=mean('guess'), even=mean('even'), closer_elections_at_25=int((each['25%'] < each['0%'] - 1e-9).sum()), further_elections_at_25=int((each['25%'] > each['0%'] + 1e-9).sum()),
                         to_2004={k: round(float(each.loc[each.index <= 2004, k].mean()), 3) for k in each}, since_2008={k: round(float(each.loc[each.index >= 2008, k].mean()), 3) for k in each})
    x = N.guess.where(N.guess.notna(), N['mix']).astype(float); a = pd.DataFrame({'year': N.year, 'days': N.days, 'a': (N['mix'] - N.dem).abs(), 'b': (0.75 * N['mix'] + 0.25 * x - N.dem).abs(), 'c': (0.75 * N['mix'] + 0.25 * 50 - N.dem).abs()})
    out['longer']['late'] = late({int(y): list(zip(g.a, g.b, g.c)) for y, g in a[a.days.isin(LATE)].groupby('year')})
    E = N[(N.days == 1) & N.whole.notna()]
    out['longer']['whole_last_day'] = {'n': int(len(E)), **shares(E, 'whole'), 'polls_alone': round(float((E.polls - E.dem).abs().mean()), 3), 'whole_alone': round(float((E.whole - E.dem).abs().mean()), 3), 'closer_at_25': better(E, 'whole', 0.25),
                                       'by_year': {int(r.year): {'mix': round(r.mix - r.dem, 2), 'polls': round(r.polls - r.dem, 2), 'whole': round(r.whole - r.dem, 2)} for r in E.itertuples()}}

    # ---------------------------------------------------------------- a share that grows as the vote nears
    now_ = lambda D, others=False: [I.past(int(y), int(d), others) for y, d in zip(D.year, D.days)]
    A = base[['year', 'days', 'poll_share', 'national_polls', 'fundamentals', 'national_actual']].copy(); A.columns = ['year', 'days', 'w', 'P', 'A', 'dem']; A['P'] = A.P.fillna(A.A); A['x'] = now_(A); A['x'] = A.x.astype(float)
    Z = pd.DataFrame([{'year': int(r.cycle), 'days': int(r.days), 'w': float(M.curve(curve, int(r.days))), 'P': r.avg, 'A': prior[int(r.cycle)], 'dem': dem[int(r.cycle)]} for r in tl.itertuples()])
    Y = Z[Z.year >= 1992].copy(); Y['x'] = pd.Series(now_(Y), index=Y.index, dtype=float); Z['x'] = pd.Series(now_(Z, True), index=Z.index, dtype=float)
    last = lambda D: D[(D.days == 1) & D.year.isin(list(whole))].assign(x=lambda d: d.year.map(whole))
    out['shift'] = {'full': full, 'start': start, 'main': shift(A, full, start), 'simple': shift(Y, full, start), 'longer': shift(Z, full, start),
                    'whole': {k: {q: v for q, v in shifted(last(D), full, start, (1,)).items() if q in ('without', 'with')} for k, D in (('main', A), ('simple', Y))}}
    M.SET['issues_weight'] = (full, start); O, N_ = pd.read_csv('data/backtest_recommended.csv'), B.run()      # the whole back-test, states and all, without the issues and with them
    out['shift']['backtest'] = {k: {'late': score(R[R.days.isin(LATE)]), 'mid': score(R[R.days.isin(MID)])} for k, R in (('without', O), ('with', N_))}
    json.dump(out, open('data/issues_test.json', 'w'), indent=1)
    H = out['shift']; print('A GROWING SHARE', full, start); [print('  ', k, H[k]['first'], H[k]['n'], {a: {b: c for b, c in H[k][a].items() if b != 'by_year'} for a in ('late', 'mid', 'all')}, H[k]['picked'], H[k]['ways']) for k in ('main', 'simple', 'longer')]; print('  ', H['whole'], H['backtest'])
    show = lambda d: ' '.join(f'{k}:{v}' for k, v in d.items())
    print('MAIN national miss by distance'); [print('  ', q, show(v)) for q, v in main_['national'].items()]
    print('MAIN by election, average of the ten distances'); [print('  ', y, show(v)) for y, v in main_['by_year'].items()]
    avg = lambda v: round(float(np.mean(list(v.values()))), 3); print('MAIN average of the ten distances', {q: avg(v) for q, v in main_['national'].items()}, '| a plain 50-50', {q: avg(v) for q, v in main_['even'].items()})
    print('MAIN one more equal part', main_['equal_part']['share'], avg(main_['equal_part']['national']), main_['equal_part']['by_year'], '| lean', main_['lean'])
    print('MAIN whole forecast'); [print('  ', k, {a: b for a, b in v.items() if a != 'by_days'}) for k, v in main_['runs'].items()]
    print('LAST TWO WEEKS, main and longer'); [print('  ', {k: v for k, v in z.items() if k != 'by_year'}, z['by_year']) for z in (main_['late'], out['longer']['late'])]
    print('LAST DAY'); [print('  ', k, v) for k, v in out['last_day']['runs'].items()]; print('  ', out['last_day']['national'], out['last_day']['whole_model'])
    print('LONGER', {k: v for k, v in out['longer'].items() if k not in ('by_days', 'whole_last_day')}); [print('  ', d, show(v)) for d, v in out['longer']['by_days'].items()]; print('  ', out['longer']['whole_last_day'])


if __name__ == '__main__':
    main()
