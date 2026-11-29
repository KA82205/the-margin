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
# what the lesson itself says: the elections it checks, and how many each rule called there
LESSON = {'from': 1960, 'to': 2016, 'n': 15, 'misery': 13, 'growth': 12, 'positive': 9,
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
    if failed: raise Held('; '.join(failed) + (f' (kept: {", ".join(changed)})' if changed else ''))
    return changed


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
