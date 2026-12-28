"""Each forecast's own numbers, checked before it is published or kept: every chance between 0 and 1, every margin within
100 points either way, every share of the vote between 0 and 100, every forecast inside its 80% prediction interval, the
simulated totals in range and in order, the distributions adding up to one, and the right number of states, districts or
races. A failed check stops the run before anything is written, so the last forecast stays; the error names the numbers
that failed. For the Senate, House and governor forecasts it shows in their health files (docs/api/health/); for the
presidential forecast, as a failed run on GitHub.

    presidential(F)   data/forecast_2028.json as run_2028.py writes it
    senate(out)       data/senate/<year>/forecast.json as senate/live.py makes it
    house(out)        data/house/<year>/forecast.json as house/live.py makes it
    governor(out)     data/governor/<year>/forecast.json as governor/gov_live.py makes it

Tests: python tests/test_output_checks.py
"""
import math

TOL = 0.05                      # figures are saved rounded, to two decimals at most


class Checks:
    def __init__(self, what):
        self.what, self.bad = what, []

    def need(self, ok, msg):
        if not ok: self.bad.append(msg)
        return ok

    @staticmethod
    def num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    def within(self, where, x, lo, hi, kind, none=False):
        if x is None and none: return
        self.need(self.num(x) and lo - TOL <= x <= hi + TOL, f'{where}: {kind} of {x}')

    def chance(self, where, x, none=False):
        if x is None and none: return
        self.need(self.num(x) and -1e-9 <= x <= 1 + 1e-9, f'{where}: a chance of {x}')

    def margin(self, where, x, none=False):
        self.within(where, x, -100, 100, 'a margin', none)

    def share(self, where, x, none=False):
        self.within(where, x, 0, 100, 'a share', none)

    def order(self, where, lo, mid, hi):
        if all(self.num(v) for v in (lo, mid, hi)):
            self.need(lo - TOL <= mid <= hi + TOL, f'{where}: {mid} outside its 80% interval, {lo} to {hi}')

    def adds_to_one(self, where, d):
        vals = list(d.values()) if isinstance(d, dict) else list(d or [])
        ok = vals and all(self.num(v) and v >= -1e-9 for v in vals)
        s = sum(vals) if ok else float('nan')
        self.need(ok and abs(s - 1) < 0.01, f'{where}: adds up to {s:.4f}, not 1')

    def done(self):
        if self.bad:
            more = f'; and {len(self.bad) - 8} more' if len(self.bad) > 8 else ''
            raise RuntimeError(f'What was computed does not look right, so the last forecast stays ({self.what}): ' + '; '.join(self.bad[:8]) + more)
        return True


def _race(c, where, r, prob=('p_dem',), maybe=(), margins=('margin', 'low80', 'high80'), maybe_margins=()):
    for k in prob: c.chance(f'{where} {k}', r.get(k))
    for k in maybe: c.chance(f'{where} {k}', r.get(k), none=True)
    for k in margins: c.margin(f'{where} {k}', r.get(k))
    for k in maybe_margins: c.margin(f'{where} {k}', r.get(k), none=True)
    c.order(where, r.get('low80'), r.get('margin'), r.get('high80'))


def _total(c, where, s, top, mean, median, lo='low80', hi='high80'):
    for k in (mean, median, lo, hi): c.within(f'{where} {k}', s.get(k), 0, top, 'a count')
    c.order(f'{where} median', s.get(lo), s.get(median), s.get(hi))
    c.order(f'{where} mean', s.get(lo), s.get(mean), s.get(hi))


def presidential(F):
    c = Checks('the presidential forecast')
    for k in ('p_dem', 'p_rep', 'p_tie', 'p_popular', 'p_vote_not_college', 'p_college_not_vote'): c.chance(k, F.get(k))
    if all(c.num(F.get(k)) for k in ('p_dem', 'p_rep', 'p_tie')):
        s = F['p_dem'] + F['p_rep'] + F['p_tie']; c.need(abs(s - 1) < 0.005, f'the chances of a win, a loss and a tie add up to {s:.4f}')
    for k in ('national', 'national_lo', 'national_hi'): c.share(k, F.get(k))
    c.order('the national vote', F.get('national_lo'), F.get('national'), F.get('national_hi'))
    ns = F.get('national_from_states') or {}
    for k in ('mean', 'lo', 'hi'): c.share(f'the national vote from the states, {k}', ns.get(k))
    c.order('the national vote from the states', ns.get('lo'), ns.get('mean'), ns.get('hi'))
    I = F.get('inputs') or {}; w, q, trust = I.get('poll_share'), I.get('issues_share'), (I.get('issues') or {}).get('dem')
    if q is not None:                         # which party people trust on the issues: a part of the national number of its own, over the last hundred days
        c.chance('the issues\' share of the national number', q); c.within('what the issues point to', trust, 30, 70, 'a share', none=not q)
        if c.num(w) and c.num(q): c.need(-1e-9 <= w + q <= 1 + 1e-9, f'the polls and the issues together count for {w + q:.3f} of the national number')
    for k in ('ev_mean', 'ev_median', 'ev_lo', 'ev_hi'): c.within(k, F.get(k), 0, 538, 'a count of electoral votes')
    c.order('electoral votes, median', F.get('ev_lo'), F.get('ev_median'), F.get('ev_hi'))
    c.order('electoral votes, mean', F.get('ev_lo'), F.get('ev_mean'), F.get('ev_hi'))
    c.need(len(F.get('ev_dist') or []) == 539, f'the electoral-vote distribution has {len(F.get("ev_dist") or [])} entries, not 539')
    c.adds_to_one('the electoral-vote distribution', F.get('ev_dist'))
    S = F.get('states') or []
    c.need(len(S) == 56, f'{len(S)} states and districts, not 56')
    ev = sum(s.get('ev') or 0 for s in S); c.need(ev == 538, f'the states\' electoral votes add up to {ev}, not 538')
    for s in S:
        w = s.get('state', '?')
        for k in ('mean', 'lo', 'hi'): c.share(f'{w} {k}', s.get(k))
        c.order(w, s.get('lo'), s.get('mean'), s.get('hi'))
        c.chance(f'{w} p_dem', s.get('p_dem')); c.chance(f'{w} tip', s.get('tip'), none=True)
    return c.done()


def senate(out):
    c = Checks('the Senate forecast')
    R = out.get('races') or []
    c.need(25 <= len(R) <= 40, f'{len(R)} races')
    for r in R:
        where = r.get('state', '?') + (' special' if r.get('special') else '')
        if r.get('fixed'):                    # decided by the ballot (two candidates of one party): no margin, and a certain winner
            c.need(r['fixed'] in ('D', 'R'), f'{where}: decided for "{r["fixed"]}"')
            c.chance(f'{where} p_dem', r.get('p_dem')); c.margin(f'{where} polls_margin', r.get('polls_margin'), none=True)
            continue
        _race(c, where, r, maybe=('p_dem_if_dem_president', 'p_dem_if_rep_president', 'incumbent_runs'), maybe_margins=('fundamentals_margin', 'polls_margin'))
    s = out.get('summary') or {}
    _total(c, 'the Democratic caucus', s, 100, 'dem_caucus_mean', 'dem_caucus_median')
    for k in ('p_dem_control', 'p_50_50'): c.chance(k, s.get(k))
    for k in ('p_dem_president', 'p_dem_control_if_dem_president', 'p_dem_control_if_rep_president', 'p_dem_both', 'p_rep_both'): c.chance(k, s.get(k), none=True)
    c.adds_to_one('the caucus distribution', out.get('caucus_distribution'))
    return c.done()


def house(out):
    c = Checks('the House forecast')
    R = out.get('districts') or []
    c.need(len(R) == 435, f'{len(R)} districts, not 435')
    for r in R:
        _race(c, f'{r.get("state", "?")}-{r.get("district", "?")}', r, maybe=('p_member_runs', 'p_dem_if_dem_president', 'p_dem_if_rep_president', 'poll_share'),
              maybe_margins=('poll_margin',))
    s = out.get('summary') or {}
    _total(c, 'Democratic seats', s, 435, 'dem_seats_mean', 'dem_seats_median')
    for k in ('p_dem_majority', 'p_tie'): c.chance(k, s.get(k))
    for k in ('p_dem_president', 'p_dem_majority_if_dem_president', 'p_dem_majority_if_rep_president', 'p_dem_both', 'p_rep_both'): c.chance(k, s.get(k), none=True)
    c.adds_to_one('the seat distribution', out.get('seat_distribution'))
    return c.done()


def governor(out):
    c = Checks('the governor forecast')
    R = out.get('races') or []
    c.need(len(R) >= 1, 'no race')
    for r in R:
        _race(c, f'{r.get("state", "?")} {r.get("year", "")}'.strip(), r, maybe=('p_runs', 'p_dem_if_dem_president', 'p_dem_if_rep_president', 'poll_share'),
              maybe_margins=('poll_margin', 'fundamentals_margin'))
    s = out.get('summary') or {}
    _total(c, 'Democratic governorships', s, 50, 'dem_mean', 'dem_median')
    for k in ('p_dem_most', 'p_even'): c.chance(k, s.get(k))
    c.chance('p_dem_president', s.get('p_dem_president'), none=True)
    c.within('races Democrats are favored in', s.get('dem_favored'), 0, len(R), 'a count')
    c.adds_to_one('the distribution of governorships', out.get('distribution'))
    return c.done()
