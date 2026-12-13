"""The misery index and the economy in election years: the rules of a high-school economics lesson, checked on every
presidential election the official monthly figures reach, and joined to the Primary Model's calls (the Research tab's
"Can the primaries and the economy call it together?").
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

Where the next election stands (build: next)
    The rules compare the election year with the year before. Until the official figures for both are in, each is
    estimated: official where published, and for the rest of the year the median forecasts of the Survey of Professional
    Forecasters (Federal Reserve Bank of Philadelphia; data/economy/spf.csv): unemployment and real GDP by quarter for
    five quarters and by year after that, consumer prices at a yearly rate by quarter and fourth quarter on fourth
    quarter by year. Real GDP per person grows at the forecasters' rate less the population's latest pace over four
    quarters (B230RC0Q173SBEA); consumer prices are carried on the seasonally adjusted index (CPIAUCSL) and turned into the
    index the study uses a year at a time. Each estimate comes with the chance that its call holds, from how far the same
    estimate, made from every survey since 1981 with the official figures up to the survey, missed the year's change by
    how far ahead it was made (track). The estimate is final when the official figures for the whole year are in.
    The chance the party in power keeps the White House comes from a model (model): the two rules' record under each
    combination of their calls, pulled toward the overall record (SHRINK), with time for change and the president's June
    approval added (ADDED), each combination weighed by how likely it is for the next election.

    python misery.py             read FRED and the survey, check what they give, keep it, and build data/misery.json
    python misery.py --offline   build data/misery.json from the figures in data/economy/
    python misery.py samples     read FRED and the survey into samples/economy/ (the "Source samples" workflow)
"""
import datetime, decimal, io, json, math, os, sys, time, urllib.error, urllib.parse, urllib.request
import numpy as np, pandas as pd

ROOT = 'data/economy'
OUT = 'data/misery.json'
FRED = 'https://fred.stlouisfed.org/graph/fredgraph.csv'
FRED_API = 'https://api.stlouisfed.org/fred/series/observations'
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
    'CPIAUCSL': ('M', '1947-01-01', (5, 1500), 0.06, 1.0),              # seasonally adjusted: its factors are revised each year
    'B230RC0Q173SBEA': ('Q', '1947-01-01', (100000, 600000), 0.02, 3.0),   # the population (thousands), for growth per person
}
STUDY = ('CPIAUCNS', 'UNRATE', 'A939RX0Q048SBEA')      # what the rules themselves are read from
SPF = 'https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/historical-data/medianLevel.xlsx'
SPF_PAGE = 'https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters'
# the survey's sheets and columns kept: 1 to 6 are the quarter before the survey, its own quarter and the next four; A to
# D its year and the three after (prices have no D). What a median can be: outside this the workbook was misread.
SPF_SHEETS = {'RGDP': '123456ABCD', 'UNEMP': '123456ABCD', 'CPI': '123456ABC'}
SPF_LIMITS = {'RGDP': (100.0, 1e6), 'UNEMP': (1.0, 25.0), 'CPI': (-20.0, 30.0)}
NEAR = 4.5                    # misses of estimates made within this many months of the same distance are pooled
SHRINK = 2                    # elections at the overall rate added to each combination's record before it is read as a
                              # chance (tests leaving one election out: about as good from 1 to 4, worse from 8)
SIGNALS = {'both': (True, True), 'misery_only': (True, False), 'growth_only': (False, True), 'neither': (False, False)}
# The model for the next election: the lesson's two rules with two things added that the forecast's own fundamentals read.
# Time for change: whether the party in power is seeking a second term. Approval: the president's net approval in June of
# the election year (Gallup's, from Alan Abramowitz's data; for the next election the forecast's own figure and its
# allowance for how far it can move by June). The two rules give a chance from how the party in power did under each
# combination of their calls (by_signals); the two additions move it as far as they moved past elections: a logistic fit
# on top of that chance (each past election's from the other elections), centred so that an average election leaves it
# as it is, the weights pulled toward none by RIDGE. Tested leaving one election out, it beat the rules alone and either
# addition alone, and is about the same for RIDGE from 0.5 to 2.
RIDGE = 1.0
APPROVAL_STEP = 20.0          # net approval is read in steps of 20 points
ADDED = ('time', 'approval')
DRAWS = 200000                # draws for the chance of the loss rule, which needs both figures at once
# what the lesson itself says: the elections it checks, how many each rule called there, and where it finds the loss rule
LESSON = {'from': 1960, 'to': 2016, 'n': 15, 'misery': 13, 'growth': 12, 'positive': 9, 'loss_rule': [1960, 1980, 2000, 2008, 2016],
          'title': 'Economic Misery and Presidential Elections', 'author': 'William Bosshardt', 'publisher': 'Council for Economic Education',
          'url': 'https://econedlink.org/resources/economic-misery-and-presidential-elections/'}
PRE = (9, 3)                  # the months and quarters of the year published by Election Day: January to September, and
                              # the first three quarters (the third's first estimate comes out at the end of October)
# The Primary Model with the two rules (together): Helmut Norpoth's Primary Model, primarymodel.com, read for the party in
# power, True where it favored that party's candidate. From 1996 the forecasts he published before each election; before
# that the model's fit to the elections it was built on, as he reports it, which misses only 1960 from 1952 on. The next
# election's call is entered here by hand once he publishes it (RUNBOOK.md): True if it favors the party in power.
PRIMARY_MODEL = {1996: True, 2000: True, 2004: True, 2008: False, 2012: True, 2016: False, 2020: True, 2024: True}
PRIMARY_MODEL_PUBLISHED = 1996
PRIMARY_MODEL_FITTED_MISSES = (1960,)
PRIMARY_MODEL_NEXT = {2028: None}


class Held(Exception):
    """FRED gave something that fails a check. It is not kept; the figures already held stay."""


# ------------------------------------------------------------------------------------------------- reading FRED
def get(url, tries=3, wait=2.0, timeout=30, binary=False):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
                body = r.read()
                return body if binary else body.decode('utf-8-sig')
        except urllib.error.HTTPError as err:
            if (err.code < 500 and err.code != 429) or attempt == tries - 1: raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            if attempt == tries - 1: raise
        time.sleep(wait * 2 ** attempt)


def fred_table(sid, start):
    """One series from `start`, as FRED's download gives it (observation_date,<series>). With a key in FRED_API_KEY (the
    repository secret of that name) it is read from FRED's API; without one, from the download link behind FRED's charts,
    which has stopped answering requests from GitHub's servers. Either way it goes through the same parse and checks.
    The key is never written or printed."""
    key = os.environ.get('FRED_API_KEY', '').strip()
    if not key:
        return get(f'{FRED}?id={sid}&cosd={start}')
    q = urllib.parse.urlencode({'series_id': sid, 'api_key': key, 'file_type': 'json', 'observation_start': start})
    obs = json.loads(get(f'{FRED_API}?{q}'))['observations']
    return f'observation_date,{sid}\n' + ''.join(f"{o['date']},{o['value']}\n" for o in obs)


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


def refresh(root=ROOT, read=None, today=None, read_spf=None):
    """Read every series from FRED and the forecasters' survey, check each, and keep what passes. Returns what changed. A
    source that cannot be read or fails a check keeps what is held, and the others are still read; the failures are then
    raised together, so the run that called this can say so."""
    read = read or fred_table
    read_spf = read_spf or (lambda: get(SPF, binary=True, timeout=60))
    os.makedirs(root, exist_ok=True); changed, failed = [], []
    for sid, (freq, start, *_) in SERIES.items():
        try:
            s = check(sid, parse(read(sid, start), sid), load(sid, root), today)
            body, path = text(s), os.path.join(root, sid + '.csv')
            if not os.path.exists(path) or open(path).read() != body:
                open(path, 'w').write(body); changed.append(sid)
        except Exception as e:                       # noqa: BLE001  the figures held stay
            failed.append(f'{sid} ({type(e).__name__}: {str(e)[:160]})')
    try:
        new = spf_check(spf_parse(read_spf()), spf_load(root))
        body, path = spf_text(new), os.path.join(root, 'spf.csv')
        if not os.path.exists(path) or open(path).read() != body:
            open(path, 'w').write(body); changed.append('the survey of ' + new.index[-1])
    except Exception as e:                           # noqa: BLE001  the surveys held stay
        failed.append(f'the Survey of Professional Forecasters ({type(e).__name__}: {str(e)[:160]})')
    if failed: raise Held('; '.join(failed) + (f' (updated all the same: {", ".join(changed)})' if changed else ''))
    return changed


# ------------------------------------------------------------------------------------- the forecasters' survey
def spf_parse(xlsx):
    """The survey's workbook of median forecasts, one row a survey ('2026Q4'), the columns of SPF_SHEETS. A cell with no
    figure ('#N/A', or blank) is left empty, never read as zero."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx), read_only=True, data_only=True); out = {}
    for sheet, cols in SPF_SHEETS.items():
        if sheet not in wb.sheetnames: raise Held(f'the workbook has no sheet {sheet}')
        rows = wb[sheet].iter_rows(values_only=True)
        head = [str(c).strip().upper() if c is not None else '' for c in next(rows)]
        if 'YEAR' not in head or 'QUARTER' not in head: raise Held(f'sheet {sheet} has no YEAR and QUARTER columns')
        for r in rows:
            d = dict(zip(head, r))
            try: y, q = int(float(d['YEAR'])), int(float(d['QUARTER']))
            except (TypeError, ValueError): continue
            rec = out.setdefault(f'{y}Q{q}', {})
            for c in cols:
                try: v = float(d.get(sheet + c))
                except (TypeError, ValueError): v = float('nan')
                rec[sheet + c] = v if v == v and abs(v) < 1e12 else float('nan')
    if not out: raise Held('the workbook has no surveys')
    return pd.DataFrame.from_dict(out, orient='index').sort_index()


def spf_check(new, old=None):
    """Raise Held if the surveys read cannot be right; otherwise return them. The latest must give every figure the
    estimate needs, nothing held may be gone or later than the latest, and a median once published does not change."""
    last = new.index[-1]
    need = [f'{v}{c}' for v in SPF_SHEETS for c in '23456AB']
    if new.loc[last, need].isna().any(): raise Held(f'the survey of {last} lacks {", ".join(c for c in need if new.loc[last, c] != new.loc[last, c])}')
    for v, (lo, hi) in SPF_LIMITS.items():
        cols = [c for c in new.columns if c.startswith(v) and len(c) == len(v) + 1]
        out_ = ((new[cols] < lo) | (new[cols] > hi)).stack(); out_ = out_[out_]
        if len(out_): w, c = out_.index[0]; raise Held(f'{c} for {w} is {new.at[w, c]:g}, outside {lo:g} to {hi:g}')
    if old is not None and len(old):
        if last < old.index[-1]: raise Held(f'the latest survey read is {last}, older than the {old.index[-1]} held')
        gone = old.index.difference(new.index)
        if len(gone): raise Held(f'{len(gone)} surveys held are gone, from {gone[0]}')
        a, b = old.reindex(columns=new.columns), new.loc[old.index]
        moved = ((a - b).abs() > 0.01 * a.abs().clip(lower=1)) & a.notna()
        if moved.any().any(): s_, c_ = moved.stack()[moved.stack()].index[0]; raise Held(f'the median {c_} of the survey of {s_} changed from {a.at[s_, c_]:g} to {b.at[s_, c_]:g}')
    return new


def spf_text(d):
    return d.to_csv(index_label='survey', float_format='%.6g')


def spf_load(root=ROOT):
    path = os.path.join(root, 'spf.csv')
    return pd.read_csv(path, index_col='survey') if os.path.exists(path) else None


# ------------------------------------------------------------------------------------------------------ the figures
def r1(x):
    """Rounded to one decimal, halves away from zero, as figures are published."""
    return None if x is None else float(decimal.Decimal(repr(round(float(x), 9))).quantize(decimal.Decimal('0.1'), rounding=decimal.ROUND_HALF_UP))


def shares(p, places=3):
    """Chances that add up to one, rounded so they still add up to one: each is cut to `places` decimals and what the
    cuts left over goes, a unit at a time, to the ones the cut took the most from. Rounded one by one, the four
    combinations of the two rules' calls can come to 100.1% or 99.9%."""
    unit = 10 ** places
    cut = {k: math.floor(v * unit + 1e-9) for k, v in p.items()}
    left = round(sum(p.values()) * unit) - sum(cut.values())
    for k in sorted(p, key=lambda k: p[k] * unit - cut[k], reverse=True)[:max(left, 0)]:
        cut[k] += 1
    return {k: cut[k] / unit for k in p}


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
                    'term1': int(r.term1), 'juneapp': float(r.juneapp),
                    'nominee': name('office_nominee'), 'other': name('challenger')})
    return out


# ------------------------------------------------------------------------------------------------- the estimate
def qi(y, q): return y * 4 + q - 1                      # a quarter as one number
def mi(y, m): return y * 12 + m - 1                     # a month as one number
def ok(v): return v is not None and v == v
def phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def survey_paths(row, when):
    """One survey's own paths by quarter number: unemployment, consumer prices (inflation at a yearly rate) and real GDP (in
    the survey's units), from the quarter before the survey to the end of the last year it gives yearly figures for. A
    quarter past its five is set so that its year comes out at the survey's figure for the year: the yearly average for
    unemployment and GDP, fourth quarter on fourth quarter for prices. None if the survey lacks its quarterly figures."""
    y, q = int(when[:4]), int(when[-1]); s = qi(y, q)
    U, C, G = {}, {}, {}
    for k in range(1, 7):
        for var, D in (('UNEMP', U), ('CPI', C), ('RGDP', G)):
            v = row.get(f'{var}{k}')
            if ok(v): D[s + k - 2] = float(v)
    if not all(s + k in D for D in (U, C, G) for k in range(0, 4)): return None
    year = lambda var, cols: {y + i: float(row[f'{var}{a}']) for i, a in enumerate(cols) if ok(row.get(f'{var}{a}'))}
    UA, GA, CA = year('UNEMP', 'ABCD'), year('RGDP', 'ABCD'), year('CPI', 'ABC')
    last = y
    for Y in range(y + 1, y + 4):
        qs = [qi(Y, k) for k in range(1, 5)]; todo = [x for x in qs if x not in U or x not in C or x not in G]
        if todo and not (Y in UA and Y in GA and Y in CA): break
        if todo:
            known = [U[x] for x in qs if x not in todo]
            v = (4 * UA[Y] - sum(known)) / len(todo)
            for x in todo: U[x] = min(25.0, max(1.0, v))
            f = math.prod((1 + C[x] / 100) ** 0.25 for x in qs if x not in todo)
            r = ((1 + CA[Y] / 100) / f) ** (1 / len(todo))
            for x in todo: C[x] = 100 * (r ** 4 - 1)
            start, fixed = G[todo[0] - 1], [G[x] for x in qs if x not in todo]
            mean_at = lambda g: (sum(fixed) + sum(start * (1 + g) ** (i + 1) for i in range(len(todo)))) / 4
            lo, hi = -0.2, 0.2
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if mean_at(mid) < GA[Y] else (lo, mid)
            for i, x in enumerate(todo): G[x] = start * (1 + (lo + hi) / 2) ** (i + 1)
        last = Y
    return {'U': U, 'C': C, 'G': G, 'last': last, 'when': when}


def as_dicts(S):
    """The series by month or quarter number, for the estimate's arithmetic."""
    out = {}
    for sid, s in S.items():
        key = (lambda t: mi(t.year, t.month)) if SERIES[sid][0] == 'M' else (lambda t: qi(t.year, (t.month - 1) // 3 + 1))
        out[sid] = {key(t): float(v) for t, v in s.dropna().items()}
    return out


def estimate(D, P, T, cut_m=None, cut_q=None):
    """The figures for T - 1 and T, unrounded: official where published by the cut-off (a month and a quarter number), and
    the survey's paths P for the rest. With no survey, the official figures alone. None if the survey does not reach T.
    Prices: the seasonally adjusted index is carried on at the survey's rates, and each month of the study's index is set
    at its value a year before times the adjusted index's change over that year. Real GDP per person: the survey's growth
    less the population's latest pace over four quarters."""
    cut_m = min(max(D['UNRATE']), max(D['CPIAUCNS']), max(D['CPIAUCSL'])) if cut_m is None else cut_m
    cut_q = min(max(D['A939RX0Q048SBEA']), max(D['B230RC0Q173SBEA'])) if cut_q is None else cut_q
    end = mi(T, 12)
    if P is not None and (P['last'] < T): return None
    un = {}
    for m in range(mi(T - 1, 1), end + 1):
        v = D['UNRATE'].get(m) if m <= cut_m else (P['U'].get(m // 3) if P else None)
        if m > cut_m and v is None: return None
        if v is not None: un[m] = v
    sa = {m: v for m, v in D['CPIAUCSL'].items() if m <= cut_m}
    for m in range(max(sa) + 1, end + 1):
        if not P or m // 3 not in P['C']: return None
        sa[m] = sa[m - 1] * (1 + P['C'][m // 3] / 100) ** (1 / 12)
    nsa = {m: v for m, v in D['CPIAUCNS'].items() if m <= cut_m}
    for m in range(max(nsa) + 1, end + 1):
        back = next((b for b in (12, 24) if m - b in nsa and m - b in sa), None)
        if back is None: return None
        nsa[m] = nsa[m - back] * sa[m] / sa[m - back]
    gl = {k: v for k, v in D['A939RX0Q048SBEA'].items() if k <= cut_q}
    pops = {k: v for k, v in D['B230RC0Q173SBEA'].items() if k <= cut_q}; pb = max(pops)
    pace = (pops[pb] / pops[pb - 4]) ** 0.25 if pb - 4 in pops else 1.0
    for x in range(max(gl) + 1, qi(T, 4) + 1):
        G = P['G'] if P else {}
        if x in G and x - 1 in G: g = G[x] / G[x - 1]
        elif G and x <= min(G): g = G[min(G) + 1] / G[min(G)]          # official figures behind the survey's own: its first quarter's pace
        else: return None
        gl[x] = gl[x - 1] * g / pace
    out = {}
    for Y in (T - 1, T):
        both = [k for k in range(1, 13) if mi(Y, k) in nsa and mi(Y - 1, k) in nsa]
        u = [un[mi(Y, k)] for k in range(1, 13) if mi(Y, k) in un]
        if not both or not u or any(qi(Z, k) not in gl for Z in (Y - 1, Y) for k in range(1, 5)): return None
        inf = 100 * (sum(nsa[mi(Y, k)] for k in both) / sum(nsa[mi(Y - 1, k)] for k in both) - 1)
        out[Y] = {'inflation': inf, 'unemployment': sum(u) / len(u), 'misery': inf + sum(u) / len(u),
                  'growth': 100 * (sum(gl[qi(Y, k)] for k in range(1, 5)) / sum(gl[qi(Y - 1, k)] for k in range(1, 5)) - 1),
                  'months': sum(1 for k in range(1, 13) if mi(Y, k) <= cut_m), 'quarters': sum(1 for k in range(1, 5) if qi(Y, k) <= cut_q)}
    return out


def track(D, spf):
    """How far the estimate has missed: from every survey that forecast prices (since 1981), for each year it reaches
    that is over, the estimate made with the official figures to the end of the quarter before the survey (as they stand
    today), against the official figures. Each miss is in the change from the year before, the thing the rules read,
    with how many months before the end of the year the estimate was made."""
    full_m = min(max(D['UNRATE']), max(D['CPIAUCNS']), max(D['CPIAUCSL'])); full_q = min(max(D['A939RX0Q048SBEA']), max(D['B230RC0Q173SBEA']))
    last = min(full_m // 12 if full_m % 12 == 11 else full_m // 12 - 1, full_q // 4 if full_q % 4 == 3 else full_q // 4 - 1)
    official = {}; rows = []
    for when, row in spf.iterrows():
        y, q = int(when[:4]), int(when[-1])
        P = survey_paths(row.to_dict(), when)
        if P is None: continue
        cut_m, cut_q = (mi(y, 3 * (q - 1)), qi(y, q - 1)) if q > 1 else (mi(y - 1, 12), qi(y - 1, 4))
        for T in range(y, min(P['last'], last) + 1):
            e = estimate(D, P, T, cut_m, cut_q)
            if e is None: continue
            a = official.get(T) or official.setdefault(T, estimate(D, None, T))
            rows.append({'survey': when, 'year': T, 'h': mi(T, 12) - cut_m,
                         'em': (a[T]['misery'] - a[T - 1]['misery']) - (e[T]['misery'] - e[T - 1]['misery']),
                         'eg': (a[T]['growth'] - a[T - 1]['growth']) - (e[T]['growth'] - e[T - 1]['growth']),
                         'dm': a[T]['misery'] - a[T - 1]['misery'], 'dg': a[T]['growth'] - a[T - 1]['growth'],
                         'dm_est': e[T]['misery'] - e[T - 1]['misery'], 'dg_est': e[T]['growth'] - e[T - 1]['growth']})
    return rows


def spread(rows, h, skip=None):
    """The typical miss (root mean square) of estimates made within NEAR months of h before the end of their year, for
    the misery index's change and for growth's, how many there were, and how the two misses went together."""
    near = [r for r in rows if abs(r['h'] - h) <= NEAR and r['year'] != skip]
    if len(near) < 8: return None
    em, eg = np.array([r['em'] for r in near]), np.array([r['eg'] for r in near])
    return {'misery': float(np.sqrt((em ** 2).mean())), 'growth': float(np.sqrt((eg ** 2).mean())), 'n': len(near),
            'years': len({r['year'] for r in near}), 'rho': float(np.corrcoef(em, eg)[0, 1])}


def chances(dm, dg, sm, sg, rho, combos=False):
    """The chance that the misery index has not risen (dm, its estimated change, with a typical miss sm), that growth is
    faster (dg, sg), and that both go against the party in power (the loss rule). A miss of 0 means the figure is final.
    With combos, also the chance of each combination of the two rules' calls (SIGNALS)."""
    pm = (1.0 if dm <= 0 else 0.0) if sm == 0 else phi(-dm / sm)
    pg = (1.0 if dg > 0 else 0.0) if sg == 0 else phi(dg / sg)
    z = np.random.default_rng(538).standard_normal((2, DRAWS))
    m = dm + sm * z[0]; g = dg + sg * (rho * z[0] + math.sqrt(max(0.0, 1 - rho ** 2)) * z[1])
    out = (pm, pg, float(((m > 0) & (g < 0)).mean()))
    if not combos: return out
    cm, cg = {True: m <= 0, False: m > 0}, {True: g > 0, False: g <= 0}
    return out + ({k: float((cm[a] & cg[b]).mean()) for k, (a, b) in SIGNALS.items()},)


def calibration(rows):
    """Chances made the same way for each past estimate, with the misses of its own year left out: the average chance of
    the side each leaned to, and how often that side came true. A lean of exactly even is left out."""
    out = {}
    for key, est, act, keeps in (('misery', 'dm_est', 'dm', lambda d: d <= 0), ('growth', 'dg_est', 'dg', lambda d: d > 0)):
        said, came = [], []
        for r in rows:
            sp = spread(rows, r['h'], skip=r['year'])
            if not sp: continue
            p = phi(-r[est] / sp[key]) if key == 'misery' else phi(r[est] / sp[key])
            if p == 0.5: continue
            said.append(max(p, 1 - p)); came.append(keeps(r[act]) == (p > 0.5))
        if not said: return None                     # too few past estimates to say
        out[key] = {'said': round(float(np.mean(said)), 3), 'came_true': round(float(np.mean(came)), 3), 'n': len(said)}
    return out


def standing(S, spf, year, party):
    """Where the election of `year` stands: each year's figures as estimated today, each rule's lean and its chance, or
    the rule's call once the official figures are in."""
    D = as_dicts(S); cut_m = min(max(D['UNRATE']), max(D['CPIAUCNS']), max(D['CPIAUCSL'])); cut_q = min(max(D['A939RX0Q048SBEA']), max(D['B230RC0Q173SBEA']))
    h_m, h_g = mi(year, 12) - cut_m, mi(year, 12) - (cut_q // 4 * 12 + cut_q % 4 * 3 + 2)
    last = spf.index[-1] if spf is not None and len(spf) else None
    P = survey_paths(spf.loc[last].to_dict(), last) if last else None
    est = estimate(D, None if (h_m <= 0 and h_g <= 0) else P, year, cut_m, cut_q)
    pops = D['B230RC0Q173SBEA']; pb = max(k for k in pops if k <= cut_q)
    out = {'year': year, 'party': party, 'survey': last, 'survey_page': SPF_PAGE, 'through': {'prices': f'{cut_m // 12}-{cut_m % 12 + 1:02d}', 'output': f'{cut_q // 4}-{cut_q % 4 * 3 + 1:02d}'},
           'ahead': {'misery': max(h_m, 0), 'growth': max(h_g, 0)}, 'final_by': f'{year + 1}-01',
           'population': round(100 * (pops[pb] / pops[pb - 4] - 1), 2) if pb - 4 in pops else None}
    if est is None: return dict(out, status='waiting')
    shown = {}
    for Y in (year - 1, year):
        f = est[Y]; i, u, g = r1(f['inflation']), r1(f['unemployment']), r1(f['growth'])
        shown[str(Y)] = {'inflation': i, 'unemployment': u, 'misery': r1(i + u), 'growth': g, 'months': f['months'], 'quarters': f['quarters']}
    a, b = shown[str(year - 1)], shown[str(year)]
    dm, dg = est[year]['misery'] - est[year - 1]['misery'], est[year]['growth'] - est[year - 1]['growth']
    final = {'misery': h_m <= 0, 'growth': h_g <= 0}
    rows = track(D, spf) if spf is not None else []
    sp_m, sp_g = spread(rows, h_m), spread(rows, h_g)
    if (not final['misery'] and not sp_m) or (not final['growth'] and not sp_g): return dict(out, status='waiting', years=shown)
    sm = 0.0 if final['misery'] else sp_m['misery']; sg = 0.0 if final['growth'] else sp_g['growth']
    rho = (sp_m or sp_g or {'rho': 0.0})['rho']
    if final['misery']: dm = b['misery'] - a['misery']                   # a final figure is read as the rule reads it: rounded
    if final['growth']: dg = b['growth'] - a['growth']
    pm, pg, pl, combos = chances(dm, dg, sm, sg, rho, combos=True)
    lean = {'misery': pm >= 0.5, 'growth': pg > 0.5, 'loss_rule': pl > 0.5}
    out['combos'] = shares(combos)
    out['point'] = {'d_misery': r1(b['misery'] - a['misery']), 'd_growth': r1(b['growth'] - a['growth']), 'sd_misery': round(sm, 2), 'sd_growth': round(sg, 2)}
    out.update(status='final' if all(final.values()) else 'estimate', years=shown, final=final, lean=lean,
               change={'misery': round(dm, 2), 'growth': round(dg, 2)},
               chance={'misery': round(max(pm, 1 - pm), 3), 'growth': round(max(pg, 1 - pg), 3), 'loss_rule': round(max(pl, 1 - pl), 3)},
               misses={'misery': round(sm, 2), 'growth': round(sg, 2), 'n': (sp_m or sp_g)['n'], 'years': (sp_m or sp_g)['years'],
                       'from': int(min(r['survey'] for r in rows)[:4])} if (sp_m or sp_g) else None,
               calibration=calibration(rows) if rows else None)
    return out


HISTORY = 'data/misery_estimates.csv'


def by_signals(rows):
    """How often the party in power kept the White House under each combination of the two rules' calls, and that record
    read as a chance: SHRINK elections at the overall rate are added to each, since each rests on a handful of elections."""
    base = sum(r['won'] for r in rows) / len(rows); out = {}
    for k, (a, b) in SIGNALS.items():
        R_ = [r for r in rows if r['calls']['misery'] == a and r['calls']['growth'] == b]; won = sum(r['won'] for r in R_)
        out[k] = {'won': won, 'n': len(R_), 'rate': (won + SHRINK * base) / (len(R_) + SHRINK)}
    return out, base


def approval_now(forecast):
    """The president's net approval as the forecast holds it for June of the election year: June's own figure once it is
    a fact, else today's with the forecast's allowance for how far it can move by then (its spread, in points)."""
    try: f = json.load(open(forecast))
    except (OSError, ValueError): return None
    I = f.get('inputs') or {}; june = I.get('june_approval')
    now = june if june is not None else I.get('net_approval')
    if now is None: return None
    sd = 0.0 if june is not None else float(I.get('approval_allowance') or 0) * math.sqrt(max(float(f.get('approval_open') or 0), 0.0))
    return {'now': float(now), 'sd': round(sd, 2), 'final': june is not None}


def model(rows, combos, year, party, approval):
    """The chance the party in power keeps the White House: the two rules' record under each combination of their calls,
    with time for change and approval added (ADDED), each combination weighed by its chance for the next election and
    approval by the forecast's allowance for June. With how it did on past elections, each left out in turn: how often it
    favored the winner, the chance it gave the winner on average, and the elections it missed. None without a party in
    power or an approval figure. Time for change for the next election is read from the results: the party in power won
    the last election; it seeks a second term if it did not win the one before."""
    if not party or approval is None: return None
    y = np.array([float(r['won']) for r in rows]); n = len(rows)
    X = {'time': np.array([float(r['term1']) for r in rows]), 'approval': np.array([r['juneapp'] for r in rows]) / APPROVAL_STEP}
    key = lambda r: next(k for k, ab in SIGNALS.items() if ab == (r['calls']['misery'], r['calls']['growth']))
    lg = lambda p: math.log(p / (1 - p))
    rate = lambda idx, k: by_signals([rows[j] for j in idx])[0][k]['rate']
    def fit(idx):
        off = np.array([lg(rate([k for k in idx if k != j], key(rows[j]))) for j in idx])
        mu = {c: float(X[c][idx].mean()) for c in ADDED}; A = np.column_stack([X[c][idx] - mu[c] for c in ADDED]); b = np.zeros(len(ADDED))
        for _ in range(100):
            p = 1 / (1 + np.exp(-(off + A @ b))); W = p * (1 - p) + 1e-9
            b = b + np.linalg.solve(A.T @ (A * W[:, None]) + RIDGE * np.eye(len(ADDED)), A.T @ (y[idx] - p) - RIDGE * b)
        return b, mu
    chance = lambda r_, b, mu, v: 1 / (1 + math.exp(-(lg(r_) + sum(bj * (v[c] - mu[c]) for bj, c in zip(b, ADDED)))))
    P = []
    for i in range(n):
        tr = [j for j in range(n) if j != i]; b, mu = fit(tr)
        P.append(chance(rate(tr, key(rows[i])), b, mu, {c: X[c][i] for c in ADDED}))
    P = np.array(P); b, mu = fit(list(range(n)))
    won = lambda r: r['party'] if r['won'] else ('R' if r['party'] == 'D' else 'D')
    by_year = {r['year']: won(r) for r in rows}; terms, k = 0, year - 4
    while by_year.get(k) == party: terms += 1; k -= 4
    nodes, weights = np.polynomial.hermite_e.hermegauss(40); weights = weights / weights.sum()
    if approval['sd'] <= 0: nodes, weights = np.zeros(1), np.ones(1)
    rec, base = by_signals(rows)
    p = sum(c * sum(w * chance(rec[k]['rate'], b, mu, {'time': 1.0 if terms == 1 else 0.0, 'approval': (approval['now'] + approval['sd'] * x) / APPROVAL_STEP})
                    for w, x in zip(weights, nodes)) for k, c in combos.items())
    first = [r for r in rows if r['term1']]; longer = [r for r in rows if not r['term1']]
    return {'p': round(float(p), 3), 'party': party, 'terms': terms, 'approval': approval, 'ridge': RIDGE,
            'record': {k: {'won': v['won'], 'n': v['n'], 'rate': round(v['rate'], 3)} for k, v in rec.items()},
            'overall': {'won': int(sum(r['won'] for r in rows)), 'n': n},
            'first_term': {'won': sum(r['won'] for r in first), 'n': len(first)}, 'longer': {'won': sum(r['won'] for r in longer), 'n': len(longer)},
            'test': {'right': int(((P > 0.5) == (y == 1)).sum()), 'n': n, 'to_winner': round(float(np.mean(np.where(y == 1, P, 1 - P))), 3),
                     'brier': round(float(np.mean((P - y) ** 2)), 3), 'missed': [{'year': r['year'], 'p': round(float(q), 3)} for r, q in zip(rows, P) if (q > 0.5) != r['won']]}}


def primary_model(row):
    """The Primary Model's call for the party in power in an election (True: it favored that party's candidate), or None
    where there is none: PRIMARY_MODEL, the next election's entry once it is made, and before 1996 the model's fit."""
    y = row['year']
    if y in PRIMARY_MODEL: return PRIMARY_MODEL[y]
    if y in PRIMARY_MODEL_NEXT: return PRIMARY_MODEL_NEXT[y]
    if y < PRIMARY_MODEL_PUBLISHED: return row['won'] != (y in PRIMARY_MODEL_FITTED_MISSES)
    return None


def together(rows, nxt):
    """The Primary Model and the two rules together: the party in power is favored only where the Primary Model favors its
    candidate and both rules do (the misery index has not risen, growth is faster); otherwise the challenger is. Each
    election with each part's call, the record of each and of both together, the same with only the figures published by
    Election Day (PRE), which elections each part caught for the other, and where the next election stands: the Primary
    Model's call once entered, and the chance that both rules end up favoring the party in power."""
    both = lambda c: bool(c['misery'] and c['growth'])
    R = []
    for r in rows:
        pm = primary_model(r)
        if pm is None: continue
        R.append({'year': r['year'], 'party': r['party'], 'nominee': r['nominee'], 'other': r['other'], 'won': r['won'],
                  'most_votes': r['most_votes'], 'published': r['year'] >= PRIMARY_MODEL_PUBLISHED, 'pm': bool(pm),
                  'rules': both(r['calls']), 'call': bool(pm) and both(r['calls']), 'pre_call': bool(pm) and both(r['pre']['calls'])})
    if not R: return None
    right = lambda k, S=R: sum(x[k] == x['won'] for x in S)
    miss = lambda k: [x['year'] for x in R if x[k] != x['won']]
    pub = [x for x in R if x['published']]
    rec = {'n': len(R), 'first': R[0]['year'], 'last': R[-1]['year'], **{k: right(k) for k in ('call', 'pm', 'rules', 'pre_call')},
           'missed': {k: miss(k) for k in ('call', 'pm', 'rules', 'pre_call')},
           'published': {'first': PRIMARY_MODEL_PUBLISHED, 'n': len(pub), 'call': right('call', pub), 'pm': right('pm', pub)},
           'caught': {'by_rules': [x['year'] for x in R if x['pm'] != x['won'] and x['call'] == x['won']],
                      'by_pm': [x['year'] for x in R if x['rules'] != x['won'] and x['call'] == x['won']]},
           'split': [x['year'] for x in R if x['won'] != x['most_votes']]}
    C = nxt.get('combos') or {}; year = nxt.get('year')
    nx = {'year': year, 'party': nxt.get('party'), 'pm': PRIMARY_MODEL_NEXT.get(year), 'status': nxt.get('status'),
          'rules': C.get('both'), 'lean': nxt.get('lean'), 'chance': nxt.get('chance'), 'done': bool(nxt.get('done'))}
    return {'rows': R, 'record': rec, 'next': nx}


def build(root=ROOT, out=OUT, forecast='data/forecast_2028.json', history=HISTORY, today=None):
    """Every election the figures reach, each rule's call and its record, and where the next election stands. Written to
    data/misery.json for the Research tab, with a line in data/misery_estimates.csv each day the estimate of the next
    election moves. None, and nothing written, if the study's figures are not in data/economy/."""
    S = {sid: load(sid, root) for sid in SERIES}
    if any(S[sid] is None or not len(S[sid]) for sid in STUDY): return None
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
    have = all(S[sid] is not None and len(S[sid]) for sid in SERIES)
    nxt = dict(standing(S, spf_load(root), year, party) if have else {'year': year, 'party': party, 'status': 'waiting'},
               date=MO.ELECTION[year], done=any(r['year'] == year for r in rows))
    if nxt.get('combos'): nxt['model'] = model(rows, nxt['combos'], year, party, approval_now(forecast))
    gaps = [f'{d:%Y-%m}' for sid in ('CPIAUCNS', 'UNRATE') for d in pd.date_range(S[sid].index[0], S[sid].index[-1], freq='MS').difference(S[sid].index)]
    J = {'rows': rows, 'record': rec, 'next': nxt, 'lesson': LESSON, 'pre': {'months': PRE[0], 'quarters': PRE[1]},
         'through': {'prices': f'{S["CPIAUCNS"].index[-1]:%Y-%m}', 'unemployment': f'{S["UNRATE"].index[-1]:%Y-%m}', 'output': f'{S["A939RX0Q048SBEA"].index[-1]:%Y-%m}'},
         'never_published': sorted(set(gaps))}
    J['together'] = together(rows, nxt)
    if out:
        tmp = out + '.tmp'; json.dump(J, open(tmp, 'w'), indent=1); os.replace(tmp, out)
        if history and nxt.get('years'): log(history, nxt, today or datetime.date.today().isoformat())
    return J


def log(path, nxt, day):
    """One line for each day the estimate of the next election moved: what it was read from and what it said. The day's
    line is replaced if it moves again the same day; earlier lines are never changed."""
    y = nxt['year']; a, b = nxt['years'][str(y - 1)], nxt['years'][str(y)]; ch, ln = nxt.get('chance') or {}, nxt.get('lean') or {}
    row = {'date': day, 'year': y, 'status': nxt['status'], 'survey': nxt['survey'], 'prices_through': nxt['through']['prices'], 'output_through': nxt['through']['output'],
           'misery_before': a['misery'], 'misery': b['misery'], 'growth_before': a['growth'], 'growth': b['growth'],
           'misery_keeps': ln.get('misery'), 'misery_chance': ch.get('misery'), 'growth_keeps': ln.get('growth'), 'growth_chance': ch.get('growth'),
           'loss_rule': ln.get('loss_rule'), 'loss_rule_chance': ch.get('loss_rule'), 'model_keeps': (nxt.get('model') or {}).get('p')}
    row = {k: '' if v is None else v for k, v in row.items()}       # a figure not there is written empty, and read back the same
    old = pd.read_csv(path, dtype=str, keep_default_na=False).to_dict('records') if os.path.exists(path) else []
    same = lambda r: all(str(r.get(k, '')) == str(v) for k, v in row.items() if k != 'date')
    if old and same(old[-1]): return
    if old and old[-1]['date'] == day: old = old[:-1]
    pd.DataFrame(old + [row]).to_csv(path, index=False)


# ------------------------------------------------------------------------------------------------------------- run
def main(argv):
    if argv[:1] == ['samples']:                      # the "Source samples" workflow: FRED as it is, into samples/economy/
        os.makedirs('samples/economy/raw', exist_ok=True)
        def read(sid, start):
            t = get(f'{FRED}?id={sid}&cosd={start}'); open(f'samples/economy/raw/{sid}.csv', 'w').write(t); return t
        def read_spf():
            b = get(SPF, binary=True, timeout=60); open('samples/economy/raw/medianLevel.xlsx', 'wb').write(b); return b
        print('samples/economy:', refresh('samples/economy', read, read_spf=read_spf)); return 0
    if '--offline' not in argv:
        try: print('Changed:', ', '.join(refresh()) or 'nothing')
        except Held as e: print(f'::warning::Economic figures not read: {e}')
    J = build(); print(json.dumps(J['record'], indent=1)); return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
