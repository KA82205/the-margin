"""The misery index and the economy in election years: the rules of a high-school economics lesson, checked on every
presidential election the official monthly figures reach (the Research tab's "Can the misery index call the election?").
Nothing here is used by the forecast.

The lesson
    William Bosshardt, "Economic Misery and Presidential Elections", EconEdLink (Council for Economic Education),
    https://econedlink.org/resources/economic-misery-and-presidential-elections/. Its rules (slide 3):
        growth           the party in power usually wins if real GDP per capita grows faster (a higher percentage) in the
                         election year than in the year before
        misery           the party in power usually wins if the misery index, inflation plus unemployment, has not risen
                         from the year before the election to the election year
        guaranteed loss  the party in power has always lost when growth was slower in the election year than the year
                         before and the misery index rose
    and, as a first try that it improves on (slide 2), growth above zero in the election year. The lesson checks them on
    1960 to 2016 (LESSON below, with its own counts).

The figures, from FRED (Federal Reserve Bank of St. Louis), kept in data/economy/ (one file a series: date,value)
    CPIAUCNS          consumer prices, all urban consumers, not seasonally adjusted (Bureau of Labor Statistics), monthly
                      from 1913. A year's inflation is the change in its average price level from the year before's, as
                      the Bureau gives annual inflation.
    UNRATE            the unemployment rate (Bureau of Labor Statistics), monthly from 1948, averaged by year
    A939RX0Q048SBEA   real GDP per capita, chained dollars (Bureau of Economic Analysis), quarterly from 1947, averaged
                      by year
    Each figure is rounded to one decimal, as published, before it is added or compared, as the lesson does. A month that
    was never published (October 2025, in the federal shutdown) is left out: a comparison of two years uses the months
    both have. The first election the rules can be checked on is 1952: unemployment by month starts in 1948 and output
    by quarter in 1947, and each rule needs the year before the election and, for growth or inflation, the year before
    that.

    python misery.py             read FRED, check what it gives, keep it, and build data/misery.json
    python misery.py --offline   build data/misery.json from the figures in data/economy/
    python misery.py samples     read FRED into samples/economy/ (the "Source samples" workflow)
"""
import datetime, decimal, io, json, os, sys, time, urllib.error, urllib.request
import pandas as pd

ROOT = 'data/economy'
OUT = 'data/misery.json'
FRED = 'https://fred.stlouisfed.org/graph/fredgraph.csv'
AGENT = {'User-Agent': 'the-margin/1.0 (research)'}
# series: (how often, the first period it must reach back to, the lowest and highest believable value, the largest
# believable step from one period to the next in a NEW figure, and the largest believable revision to a figure already
# held). Steps are fractions of the level, but points for the unemployment rate. Revisions are a percent of the level for
# consumer prices (which, not seasonally adjusted, are never revised), points for the unemployment rate, and points of
# growth over four quarters for real GDP per capita, since a new base year moves every level at once. The limits catch
# a broken download or a change of units, not a real shock: a month like April 2020 (unemployment up ten points) passes.
SERIES = {
    'CPIAUCNS': ('M', '1913-01-01', (5, 1500), 0.06, 0.05),
    'UNRATE': ('M', '1948-01-01', (0.5, 30), 12.0, 0.5),
    'A939RX0Q048SBEA': ('Q', '1947-01-01', (10000, 250000), 0.15, 3.0),
}
# what the lesson itself says: the elections it checks, how many each rule called there, and where it finds the loss rule
LESSON = {'from': 1960, 'to': 2016, 'n': 15, 'misery': 13, 'growth': 12, 'positive': 9, 'loss_rule': [1960, 1980, 2000, 2008, 2016],
          'title': 'Economic Misery and Presidential Elections', 'author': 'William Bosshardt', 'publisher': 'Council for Economic Education',
          'url': 'https://econedlink.org/resources/economic-misery-and-presidential-elections/'}
PRE = (9, 3)                  # the months and quarters of the year published by Election Day: January to September, and
                              # the first three quarters (the third's first estimate comes out at the end of October)


class Held(Exception):
    """FRED gave something that fails a check. It is not kept; the figures already held stay."""


# ------------------------------------------------------------------------------------------------- reading FRED
def get(url, tries=3, wait=2.0, timeout=30):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
                return r.read().decode('utf-8-sig')
        except urllib.error.HTTPError as err:
            if (err.code < 500 and err.code != 429) or attempt == tries - 1: raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            if attempt == tries - 1: raise
        time.sleep(wait * 2 ** attempt)


def parse(text, sid):
    """FRED's download as a series by date. A missing value ('.' or blank) is left out, never read as zero."""
    d = pd.read_csv(io.StringIO(text), dtype=str)
    date = next((c for c in d.columns if c.lower() in ('observation_date', 'date')), None)
    if date is None or sid not in d.columns: raise Held(f'{sid}: the download has no date or no {sid} column ({", ".join(d.columns)[:80]})')
    v = pd.to_numeric(d[sid].str.strip().replace({'.': None, '': None}), errors='coerce')
    s = pd.Series(v.values, index=pd.to_datetime(d[date]), name=sid).dropna()
    return s[~s.index.duplicated(keep='last')].sort_index()


def check(sid, s, old=None, today=None):
    """Raise Held if the figures cannot be right; otherwise return them."""
    freq, start, (lo, hi), step, revision = SERIES[sid]; today = today or datetime.date.today()
    if s.empty: raise Held(f'{sid}: no figures')
    if s.index[0] > pd.Timestamp(start): raise Held(f'{sid}: starts in {s.index[0]:%Y-%m}, not {start[:7]}: the history is cut short')
    months = range(1, 13) if freq == 'M' else (1, 4, 7, 10)
    if any(d.day != 1 or d.month not in months for d in s.index): raise Held(f'{sid}: dates that are not the first day of a {"month" if freq == "M" else "quarter"}')
    bad = s[(s < lo) | (s > hi)]
    if len(bad): raise Held(f'{sid}: a figure outside {lo} to {hi} ({bad.iloc[0]:g} for {bad.index[0]:%Y-%m})')
    missing = pd.date_range(s.index[0], s.index[-1], freq='MS' if freq == 'M' else 'QS').difference(s.index)
    if len(missing) > 3: raise Held(f'{sid}: {len(missing)} periods missing, from {missing[0]:%Y-%m}')
    late = (pd.Timestamp(today) - s.index[-1]).days
    if late > (200 if freq == 'M' else 330): raise Held(f'{sid}: the latest figure is for {s.index[-1]:%Y-%m}, {late} days ago')
    if old is not None and len(old):
        gone = old.index.difference(s.index)
        if len(gone): raise Held(f'{sid}: {len(gone)} periods held before are gone, from {gone[0]:%Y-%m}')
        both = old.index
        if freq == 'Q':
            ratio = float((s[both] / old).median())
            if not 0.6 < ratio < 1.6: raise Held(f'{sid}: every level moved by a factor of {ratio:.2f}: different units?')
            moved = (100 * s.pct_change(4)[both] - 100 * old.pct_change(4)).abs().dropna()
        elif sid == 'UNRATE':
            moved = (s[both] - old).abs()
        else:
            moved = 100 * (s[both] / old - 1).abs()
        if len(moved) and moved.max() > revision:
            raise Held(f'{sid}: the figure for {moved.idxmax():%Y-%m} was revised by {moved.max():.3f}, more than {revision:g}')
        new = s[s.index > old.index[-1]]
        if len(new):
            run = pd.concat([old.tail(1), new]).astype(float)
            jump = (run.diff() if sid == 'UNRATE' else run.pct_change()).abs().dropna()
            if jump.max() > step: raise Held(f'{sid}: the new figure for {jump.idxmax():%Y-%m} moved by {jump.max():.3f}, more than {step:g}')
    return s


def text(s):
    return 'date,value\n' + ''.join(f'{d:%Y-%m-%d},{v:g}\n' for d, v in s.items())


def load(sid, root=ROOT):
    path = os.path.join(root, sid + '.csv')
    if not os.path.exists(path): return None
    d = pd.read_csv(path, parse_dates=['date'])
    return pd.Series(d['value'].astype(float).values, index=pd.DatetimeIndex(d['date']), name=sid)


def refresh(root=ROOT, read=None, today=None):
    """Read every series from FRED, check it, and keep it where it passes. Returns the series that changed. A series that
    cannot be read or fails a check keeps the figures held, and the others are still read; the failures are then raised
    together, so the run that called this can say so."""
    read = read or (lambda sid, start: get(f'{FRED}?id={sid}&cosd={start}'))
    os.makedirs(root, exist_ok=True); changed, failed = [], []
    for sid, (freq, start, *_) in SERIES.items():
        try:
            s = check(sid, parse(read(sid, start), sid), load(sid, root), today)
            body, path = text(s), os.path.join(root, sid + '.csv')
            if not os.path.exists(path) or open(path).read() != body:
                open(path, 'w').write(body); changed.append(sid)
        except Exception as e:                       # noqa: BLE001  the figures held stay
            failed.append(f'{sid} ({type(e).__name__}: {str(e)[:160]})')
    if failed: raise Held('; '.join(failed) + (f' (updated all the same: {", ".join(changed)})' if changed else ''))
    return changed


# ------------------------------------------------------------------------------------------------------ the figures
def r1(x):
    """Rounded to one decimal, halves away from zero, as figures are published."""
    return None if x is None else float(decimal.Decimal(repr(round(float(x), 9))).quantize(decimal.Decimal('0.1'), rounding=decimal.ROUND_HALF_UP))


def day(year, p, freq):
    return pd.Timestamp(int(year), p if freq == 'M' else 3 * p - 2, 1)


def periods(s, year, which, freq):
    """The figures of `s` for the months (1-12) or quarters (1-4) `which` of `year`, by period; None if they are not all
    out yet. A period inside the series with no figure was never published, and is just left out."""
    if s is None or not len(s) or day(year, which[-1], freq) > s.index[-1]: return None
    return {p: float(s[day(year, p, freq)]) for p in which if day(year, p, freq) in s.index and s[day(year, p, freq)] == s[day(year, p, freq)]}


def change(s, year, which, freq):
    """Percent change of the average over the periods `which` of `year`, against the same periods of the year before,
    on the periods both years have (an average price level, or real GDP per capita)."""
    a, b = periods(s, year - 1, which, freq), periods(s, year, which, freq)
    if a is None or b is None: return None
    both = [p for p in which if p in a and p in b]
    return 100 * (sum(b[p] for p in both) / sum(a[p] for p in both) - 1) if both else None


def average(s, year, which, freq='M'):
    v = periods(s, year, which, freq)
    return sum(v.values()) / len(v) if v else None


def year_figures(S, year, months=12, quarters=4):
    """A year's inflation, unemployment, misery index (their sum) and growth of real GDP per capita, over its first `months`
    months and `quarters` quarters, each rounded as published. A figure not yet out is None."""
    m, q = range(1, months + 1), range(1, quarters + 1)
    inf, un, g = r1(change(S['CPIAUCNS'], year, m, 'M')), r1(average(S['UNRATE'], year, m)), r1(change(S['A939RX0Q048SBEA'], year, q, 'Q'))
    return {'inflation': inf, 'unemployment': un, 'misery': r1(inf + un) if None not in (inf, un) else None, 'growth': g}


def calls(a, b):
    """What each rule says for the party in power, from the year before the election (a) and the election year (b):
    True, it keeps the White House; False, it loses it. The loss rule is True where it applies (a loss)."""
    return {'misery': b['misery'] <= a['misery'], 'growth': b['growth'] > a['growth'], 'positive': b['growth'] > 0,
            'loss_rule': b['growth'] < a['growth'] and b['misery'] > a['misery']}


def elections():
    """Every presidential election in the site's data: the party in power, its nominee and the other party's, whether it
    kept the White House (the Electoral College) and whether it won the most votes nationally."""
    import fundamentals as FU
    t = FU.table(); res = pd.read_csv('data/results.csv')
    ec = pd.read_csv('data/abramowitz_data.csv').set_index('year').incelectvote
    nh = pd.read_csv('data/nh_primaries.csv').set_index('year')
    out = []
    for r in t.itertuples():
        y = int(r.year); g = res[res.year == y]
        if len(g): won = (g.ev[g.dem2 > 50].sum() > g.ev.sum() / 2) == bool(r.deminc)
        elif y in ec.index and ec[y] == ec[y]: won = bool(ec[y] > 50)
        else: continue
        name = lambda col: None if y not in nh.index or pd.isna(nh.at[y, col]) else str(nh.at[y, col])
        out.append({'year': y, 'party': 'D' if r.deminc else 'R', 'won': bool(won), 'most_votes': bool(r.incvote > 50), 'share': round(float(r.incvote), 1),
                    'nominee': name('office_nominee'), 'other': name('challenger')})
    return out


def trailing(S, until=None):
    """The latest twelve months against the twelve before (the misery index), and the latest four quarters against the
    four before (growth), on the months both windows have. Before an election year, this is where things stand."""
    cpi, un, gdp = (S[k].dropna() for k in ('CPIAUCNS', 'UNRATE', 'A939RX0Q048SBEA'))
    end = min(cpi.index[-1], un.index[-1]) if until is None else pd.Timestamp(until)
    win = lambda back: [end - pd.DateOffset(months=back + k) for k in range(11, -1, -1)]
    def infl(back):
        pairs = [(d, d - pd.DateOffset(months=12)) for d in win(back)]
        pairs = [(d, e) for d, e in pairs if d in cpi.index and e in cpi.index]
        return 100 * (sum(cpi[d] for d, _ in pairs) / sum(cpi[e] for _, e in pairs) - 1)
    def unemp(back):
        v = [un[d] for d in win(back) if d in un.index]; return sum(v) / len(v)
    q = gdp.index[-1]; qs = lambda back: [q - pd.DateOffset(months=3 * (back + k)) for k in range(3, -1, -1)]
    def grow(back):                                  # the four quarters ending `back` quarters ago, against the four before
        pairs = [(d, d - pd.DateOffset(months=12)) for d in qs(back)]
        pairs = [(d, e) for d, e in pairs if d in gdp.index and e in gdp.index]
        return 100 * (sum(gdp[d] for d, _ in pairs) / sum(gdp[e] for _, e in pairs) - 1)
    figs = []
    for back in (12, 0):
        i, u = r1(infl(back)), r1(unemp(back))
        figs.append({'inflation': i, 'unemployment': u, 'misery': r1(i + u), 'growth': r1(grow(4 if back else 0))})
    gap = [f'{d:%Y-%m}' for d in win(12) + win(0) if d not in un.index or d not in cpi.index]
    return {'through': f'{end:%Y-%m}', 'output_through': f'{q:%Y-%m}', 'before': figs[0], 'now': figs[1], 'skipped': sorted(set(gap)),
            'calls': calls(figs[0], figs[1])}


def so_far(S, year):
    """The election year so far against the whole year before, as the rules would read it on the figures out: None until
    the year's first month is out. Growth is None until the year's first quarter is out."""
    cpi, un, gdp = (S[k].dropna() for k in ('CPIAUCNS', 'UNRATE', 'A939RX0Q048SBEA'))
    months = sum(1 for k in range(1, 13) if day(year, k, 'M') <= min(cpi.index[-1], un.index[-1]))
    quarters = sum(1 for k in range(1, 5) if day(year, k, 'Q') <= gdp.index[-1])
    if not months: return None
    a = year_figures(S, year - 1)
    if a['misery'] is None: return None
    b = year_figures(S, year, months, max(quarters, 1)); b['growth'] = b['growth'] if quarters else None
    out = {'months': months, 'quarters': quarters, 'through': f'{day(year, months, "M"):%Y-%m}', 'before': a, 'now': b,
           'misery_call': b['misery'] <= a['misery']}
    if quarters and a['growth'] is not None:
        out.update(growth_call=b['growth'] > a['growth'], loss_rule=b['growth'] < a['growth'] and b['misery'] > a['misery'])
    return out


def build(root=ROOT, out=OUT, forecast='data/forecast_2028.json'):
    """Every election the figures reach, each rule's call and its record, and where the next election stands. Written to
    data/misery.json for the Research tab. None, and nothing written, if the figures are not in data/economy/."""
    S = {sid: load(sid, root) for sid in SERIES}
    if any(v is None or not len(v) for v in S.values()): return None
    cpi = S['CPIAUCNS']; avg_cpi = lambda y: average(cpi, y, range(1, 13))
    rows = []
    for e in elections():
        y = e['year']; a, b = year_figures(S, y - 1), year_figures(S, y)
        if None in a.values() or None in b.values(): continue
        pa, pb = year_figures(S, y - 1, *PRE), year_figures(S, y, *PRE)
        c, pc = calls(a, b), calls(pa, pb)
        rows.append({**e, **{k: [a[k], b[k]] for k in a}, 'calls': c,
                     'd_misery': r1(b['misery'] - a['misery']), 'd_growth': r1(b['growth'] - a['growth']),
                     'prices_4y': r1(100 * (avg_cpi(y) / avg_cpi(y - 4) - 1)) if avg_cpi(y - 4) else None,
                     'pre': {'misery': [pa['misery'], pb['misery']], 'growth': [pa['growth'], pb['growth']], 'calls': pc}})
    right = lambda k, R: sum(r['calls'][k] == r['won'] for r in R)
    misses = lambda k, R: [r['year'] for r in R if r['calls'][k] != r['won']]
    inside = [r for r in rows if LESSON['from'] <= r['year'] <= LESSON['to']]; outside = [r for r in rows if r not in inside]
    agree = [r for r in rows if r['calls']['misery'] == r['calls']['growth']]; loss = [r for r in rows if r['calls']['loss_rule']]
    rec = {'n': len(rows), 'first': rows[0]['year'], 'last': rows[-1]['year'], 'power_won': sum(r['won'] for r in rows),
           **{k: right(k, rows) for k in ('misery', 'growth', 'positive')},
           'misses': {k: misses(k, rows) for k in ('misery', 'growth', 'positive')},
           'agree': {'n': len(agree), 'right': right('misery', agree), 'missed': misses('misery', agree)},
           'disagree': {'years': [r['year'] for r in rows if r not in agree], 'power_won': sum(r['won'] for r in rows if r not in agree)},
           'loss_rule': {'years': [r['year'] for r in loss], 'lost': sum(not r['won'] for r in loss), 'exceptions': [r['year'] for r in loss if r['won']]},
           'lesson': {'n': len(inside), **{k: right(k, inside) for k in ('misery', 'growth', 'positive')}, 'loss_rule': [r['year'] for r in inside if r['calls']['loss_rule']]},
           'outside': {'years': [r['year'] for r in outside], **{k: right(k, outside) for k in ('misery', 'growth', 'positive')},
                       'misses': {k: misses(k, outside) for k in ('misery', 'growth')}},
           'pre': {'misery': sum(r['pre']['calls']['misery'] == r['won'] for r in rows), 'growth': sum(r['pre']['calls']['growth'] == r['won'] for r in rows),
                   'changed': {k: [r['year'] for r in rows if r['pre']['calls'][k] != r['calls'][k]] for k in ('misery', 'growth')}}}
    import model as MO
    year = max(MO.ELECTION); party = (json.load(open(forecast)).get('inputs') or {}).get('incumbent_party') if os.path.exists(forecast) else None
    nxt = {'year': year, 'date': MO.ELECTION[year], 'party': party, 'trailing': trailing(S), 'so_far': so_far(S, year),
           'done': any(r['year'] == year for r in rows)}
    gaps = [f'{d:%Y-%m}' for sid in ('CPIAUCNS', 'UNRATE') for d in pd.date_range(S[sid].index[0], S[sid].index[-1], freq='MS').difference(S[sid].index)]
    J = {'rows': rows, 'record': rec, 'next': nxt, 'lesson': LESSON, 'pre': {'months': PRE[0], 'quarters': PRE[1]},
         'through': {'prices': f'{S["CPIAUCNS"].index[-1]:%Y-%m}', 'unemployment': f'{S["UNRATE"].index[-1]:%Y-%m}', 'output': f'{S["A939RX0Q048SBEA"].index[-1]:%Y-%m}'},
         'never_published': sorted(set(gaps))}
    if out:
        tmp = out + '.tmp'; json.dump(J, open(tmp, 'w'), indent=1); os.replace(tmp, out)
    return J


# ------------------------------------------------------------------------------------------------------------- run
def main(argv):
    if argv[:1] == ['samples']:                      # the "Source samples" workflow: FRED as it is, into samples/economy/
        os.makedirs('samples/economy/raw', exist_ok=True)
        def read(sid, start):
            t = get(f'{FRED}?id={sid}&cosd={start}'); open(f'samples/economy/raw/{sid}.csv', 'w').write(t); return t
        print('samples/economy:', refresh('samples/economy', read)); return 0
    if '--offline' not in argv:
        try: print('Changed:', ', '.join(refresh()) or 'nothing')
        except Held as e: print(f'::warning::Economic figures not read: {e}')
    J = build(); print(json.dumps(J['record'], indent=1)); return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
