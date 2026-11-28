"""The chance that someone free to run again, who has not said, is on the November ballot, by years in office: one chance
below a whole number of years and another from it, the number chosen where the two chances fit who ran best. Used for
House members (house/fit.py, from data/house/members_by_seat.csv) and governors (governor/gov_fit.py, from the
governor training table).

    fit(F)              F: one row a person and election, with year, years (in office: the year less the year first
                        elected) and ran (1 if on the November ballot). The split, the two chances and the counts, and its
                        test: each year's people scored on a split and chances fitted on the other years, against one
                        chance for all fitted the same way. adopted is whether the split did better on that test.
    chance(rc, years, one)
                        the chance for someone in office that many years: by the split when it was adopted and the years
                        are known, otherwise the one chance for all
"""
import numpy as np


def split(F, least=10):
    """(years, chance below, chance from it): the whole number of years in office that best divides who ran into two
    chances, by the likelihood of who ran, with at least `least` people on each side; None if no number does."""
    best = None
    top = int(F.years.max()) + 1 if len(F) else 1
    for c in range(1, top):
        lo, hi = F[F.years < c], F[F.years >= c]
        if len(lo) < least or len(hi) < least: continue
        ll = sum(len(g) * sum(q * np.log(q) for q in (g.ran.mean(), 1 - g.ran.mean()) if q > 0) for g in (lo, hi))
        if best is None or ll > best[0] + 1e-12: best = (ll, c, float(lo.ran.mean()), float(hi.ran.mean()))
    return best[1:] if best else None


def fit(F, least=10):
    F = F[F.years.notna() & F.ran.notna()].copy(); F['years'] = F.years.astype(float); F['ran'] = F.ran.astype(int)
    s = split(F, least)
    if not s: return None
    c, lo, hi = s
    r = F.ran.values; p, one, cuts = np.zeros(len(F)), np.zeros(len(F)), {}
    for y in sorted(F.year.unique()):
        tr, te = (F.year != y).values, (F.year == y).values
        one[te] = F[tr].ran.mean(); sy = split(F[tr], least)
        if sy: cuts[str(int(y))] = sy[0]; p[te] = np.where(F[te].years < sy[0], sy[1], sy[2])
        else: p[te] = one[te]
    q = lambda x: np.clip(x, 1e-4, 1 - 1e-4)
    ll = lambda x: float(-np.mean(r * np.log(q(x)) + (1 - r) * np.log(1 - q(x))))
    d = -(r * np.log(q(p)) + (1 - r) * np.log(1 - q(p))) + (r * np.log(q(one)) + (1 - r) * np.log(1 - q(one)))
    test = {'log_loss': round(ll(p), 4), 'log_loss_one_chance': round(ll(one), 4), 'difference_se': round(float(d.std(ddof=1) / np.sqrt(len(d))), 4),
            'brier': round(float(np.mean((p - r) ** 2)), 4), 'brier_one_chance': round(float(np.mean((one - r) ** 2)), 4), 'n': int(len(F)), 'years_split_each_test': cuts}
    below = F.years < c
    return {'years': int(c), 'below': round(lo, 4), 'from': round(hi, 4), 'n_below': int(below.sum()), 'n_from': int((~below).sum()),
            'ran_below': int(F.ran[below].sum()), 'ran_from': int(F.ran[~below].sum()), 'since': int(F.year.min()), 'until': int(F.year.max()),
            'adopted': bool(test['log_loss'] < test['log_loss_one_chance']), 'test': test}


def chance(rc, years, one):
    if rc and rc.get('adopted') and years is not None and years == years:
        return rc['below'] if years < rc['years'] else rc['from']
    return one
