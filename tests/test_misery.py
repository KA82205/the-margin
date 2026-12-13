"""The figures behind the primaries and economy study (misery.py): what FRED gives is checked before it is kept, a series that fails keeps the
figures held while the others are still read, a year is compared with the one before on the months both have, each
rule is read off the figures as the lesson words it, and the election year is read as it comes in. Stand-ins for FRED
throughout; the figures in data/economy/ only for the shape of the record built from them.

    python tests/test_misery.py
"""
import datetime, json, os, sys, tempfile, urllib.parse
import pandas as pd

HERE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, HERE)
os.chdir(HERE)
import misery as MI                                                        # noqa: E402

TODAY = datetime.date(2026, 11, 29)


def months(start, end, f):
    d = pd.date_range(start, end, freq='MS'); return pd.Series([float(f(i)) for i in range(len(d))], index=d)


def quarters(start, end, f):
    d = pd.date_range(start, end, freq='QS'); return pd.Series([float(f(i)) for i in range(len(d))], index=d)


def download(sid, s, header='observation_date'):
    """FRED's download link for a series, as it gives it: a blank where a value was never published."""
    return header + ',' + sid + '\n' + ''.join(f'{d:%Y-%m-%d},{"" if v != v else f"{v:g}"}\n' for d, v in s.items())


def series(end='2026-10-01', gdp_end='2026-07-01', gap=('2025-10-01',)):
    """Stand-ins with the shape of the real ones: prices rising 0.25% a month, unemployment drifting, output per person
    growing about 2% a year, and the months never published left blank."""
    cpi = months('1913-01-01', end, lambda i: 10 * 1.0025 ** i); un = months('1948-01-01', end, lambda i: 4 + (i % 37) / 10)
    for g in gap: cpi[pd.Timestamp(g)] = un[pd.Timestamp(g)] = float('nan')
    return {'CPIAUCNS': cpi, 'UNRATE': un, 'A939RX0Q048SBEA': quarters('1947-01-01', gdp_end, lambda i: 15000 * 1.005 ** i)}


def test_a_download_is_read_and_checked():
    S = series(); s = MI.parse(download('UNRATE', S['UNRATE']), 'UNRATE')
    assert pd.Timestamp('2025-10-01') not in s.index and s.index[0] == pd.Timestamp('1948-01-01'), 'a blank month is left out, never read as zero'
    assert MI.parse(download('UNRATE', S['UNRATE'], header='DATE'), 'UNRATE').equals(s), 'the older header is read too'
    try: MI.parse('observation_date,SOMETHING\n2026-01-01,1\n', 'UNRATE'); raise AssertionError('a download without the series must be refused')
    except MI.Held: pass
    ok = {sid: MI.check(sid, MI.parse(download(sid, v), sid), today=TODAY) for sid, v in S.items()}       # one month never published passes
    def refused(sid, s, old=None, why=''):
        try: MI.check(sid, s, old, TODAY)
        except MI.Held as e: assert why in str(e), (why, str(e)); return
        raise AssertionError(f'{sid} should have been held: {why}')
    u = ok['UNRATE']
    refused('UNRATE', u[u.index >= '1950-01-01'], why='cut short')
    refused('UNRATE', u.where(u.index != pd.Timestamp('2026-03-01'), 140.0), why='outside')
    refused('UNRATE', u.drop(pd.date_range('2001-01-01', '2001-04-01', freq='MS')), why='missing')
    refused('UNRATE', u[u.index <= '2026-01-01'], why='days ago')
    refused('UNRATE', u, u.reindex(u.index.append(pd.DatetimeIndex(['2026-11-01'])), fill_value=4.0), why='are gone')
    refused('UNRATE', u.where(u.index != pd.Timestamp('2020-04-01'), u['2020-04-01'] + 1.0), u, why='revised')
    refused('UNRATE', pd.concat([u, pd.Series([20.0], index=[pd.Timestamp('2026-11-01')])]), u, why='new figure')
    MI.check('UNRATE', pd.concat([u, pd.Series([u.iloc[-1] + 10.3], index=[pd.Timestamp('2026-11-01')])]), u, TODAY)   # a month like April 2020 passes
    g = ok['A939RX0Q048SBEA']
    MI.check('A939RX0Q048SBEA', g * 0.92, g, TODAY)                             # a new base year moves every level and no growth rate: it passes
    refused('A939RX0Q048SBEA', g * 2, g, why='factor')                        # every level doubled is a change of units: held
    refused('A939RX0Q048SBEA', g / 1000, g, why='outside')                    # and thousands of dollars in place of dollars
    c = ok['CPIAUCNS']
    refused('CPIAUCNS', c.where(c.index != pd.Timestamp('1990-06-01'), c['1990-06-01'] * 1.01), c, why='revised')      # prices not seasonally adjusted are never revised


def test_fred_is_read_through_its_api_with_a_key():
    """With FRED_API_KEY set a series comes from FRED's API (the download links have stopped answering GitHub's servers),
    from its first period, and reads exactly as the download does; without a key, from the download link."""
    s = series()['UNRATE']
    api = json.dumps({'observations': [{'date': f'{d:%Y-%m-%d}', 'value': '.' if v != v else f'{v:g}'} for d, v in s.items()]})
    asked, saved = [], (MI.get, os.environ.get('FRED_API_KEY'))
    def fake(url, **kw):
        asked.append(url); return api if url.startswith(MI.FRED_API) else download('UNRATE', s)
    try:
        MI.get = fake
        os.environ['FRED_API_KEY'] = 'a-key'
        a = MI.parse(MI.fred_table('UNRATE', '1948-01-01'), 'UNRATE')
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(asked[-1]).query)
        assert asked[-1].startswith(MI.FRED_API + '?') and q['series_id'] == ['UNRATE'] and q['observation_start'] == ['1948-01-01'] and q['file_type'] == ['json'], 'with a key: the API, from the first period'
        os.environ['FRED_API_KEY'] = ''
        b = MI.parse(MI.fred_table('UNRATE', '1948-01-01'), 'UNRATE')
        assert asked[-1] == f'{MI.FRED}?id=UNRATE&cosd=1948-01-01', 'without a key: the download link'
        assert a.equals(b) and len(a) == s.notna().sum(), 'the API reads the same as the download, with a month never published left out'
    finally:
        MI.get = saved[0]
        if saved[1] is None: os.environ.pop('FRED_API_KEY', None)
        else: os.environ['FRED_API_KEY'] = saved[1]


def test_a_series_that_fails_keeps_its_figures_and_the_rest_are_read():
    S = series() | extra(); root = tempfile.mkdtemp(); asked = []; wb = lambda: workbook([('2026Q4', survey_row())])
    def reader(broken=()):
        def read(sid, start):
            asked.append((sid, start)); s = S[sid]
            return download(sid, s[s.index >= '1950-01-01'] if sid in broken else s)
        return read
    got = MI.refresh(root, reader(), TODAY, read_spf=wb)
    assert sorted(got) == sorted(list(S) + ['the survey of 2026Q4']), 'the first reading keeps every series and the survey'
    assert {sid for sid, _ in asked} == set(S) and all(start == MI.SERIES[sid][1] for sid, start in asked), 'each series is asked for from its first period'
    kept = {sid: open(os.path.join(root, sid + '.csv')).read() for sid in S}
    assert MI.refresh(root, reader(), TODAY, read_spf=wb) == [], 'the same figures again change nothing'
    S['CPIAUCNS'] = pd.concat([S['CPIAUCNS'], pd.Series([S['CPIAUCNS'].iloc[-1] * 1.002], index=[pd.Timestamp('2026-11-01')])])
    S['UNRATE'] = pd.concat([S['UNRATE'], pd.Series([4.2], index=[pd.Timestamp('2026-11-01')])])
    try: MI.refresh(root, reader(broken=('UNRATE',)), TODAY, read_spf=wb); raise AssertionError('a series that fails is reported')
    except MI.Held as e: assert 'UNRATE' in str(e) and 'cut short' in str(e) and 'CPIAUCNS' in str(e), str(e)
    assert open(os.path.join(root, 'UNRATE.csv')).read() == kept['UNRATE'], 'the series that failed keeps what it had'
    assert open(os.path.join(root, 'CPIAUCNS.csv')).read() != kept['CPIAUCNS'] and MI.load('CPIAUCNS', root).index[-1] == pd.Timestamp('2026-11-01'), 'the others are kept'
    assert MI.build(root=tempfile.mkdtemp(), out=None) is None, 'without the figures there is no record, and nothing is written'


def test_a_year_is_compared_on_the_months_both_have():
    assert [MI.r1(x) for x in (0.05, -0.05, 2.25, 3.625, 7.7000000001, None)] == [0.1, -0.1, 2.3, 3.6, 7.7, None], 'rounded as published: halves away from zero'
    cpi = months('2023-01-01', '2026-10-01', lambda i: 100 * 1.003 ** i + (2 if i % 12 == 5 else 0))     # a June bump each year: the same months must be compared
    full = MI.change(cpi, 2024, range(1, 13), 'M'); assert abs(full - 100 * (1.003 ** 12 - 1)) < 0.3
    cut = cpi.drop(pd.Timestamp('2024-06-01'))
    both = [m for m in range(1, 13) if m != 6]
    want = 100 * (sum(cpi[pd.Timestamp(2024, m, 1)] for m in both) / sum(cpi[pd.Timestamp(2023, m, 1)] for m in both) - 1)
    assert abs(MI.change(cut, 2024, range(1, 13), 'M') - want) < 1e-9, 'a month never published is left out of both years'
    assert MI.change(cpi, 2026, range(1, 13), 'M') is None and MI.change(cpi, 2026, range(1, 10), 'M') is not None, 'a year is used only once its months are out'
    un = months('2024-01-01', '2024-12-01', lambda i: 4 + i / 10).drop(pd.Timestamp('2024-10-01'))
    assert abs(MI.average(un, 2024, range(1, 13)) - sum(4 + i / 10 for i in range(12) if i != 9) / 11) < 1e-9


def test_the_rules_as_the_lesson_words_them():
    f = lambda m, g: {'misery': m, 'growth': g}
    c = MI.calls(f(7.7, 2.1), f(6.9, 2.0)); assert c == {'misery': True, 'growth': False, 'positive': True, 'loss_rule': False}, c      # 2024
    c = MI.calls(f(4.1, 5.3), f(5.6, 0.3)); assert c['loss_rule'] and not c['misery'] and not c['growth'], c                          # 1956
    c = MI.calls(f(7.0, 2.0), f(7.0, 2.0)); assert c['misery'] and not c['growth'] and not c['loss_rule'], 'a misery index that has not risen is a win; growth that is not faster is not'
    assert not MI.calls(f(5.0, 1.0), f(5.0, -0.5))['positive']


def survey_row(when='2026Q4', u=(4.1, 4.2, 4.2, 4.3, 4.3, 4.3), ua=(4.2, 4.3, 4.4, 4.5), c=(3.0, 2.8, 2.6, 2.5, 2.4, 2.4), ca=(2.9, 2.5, 2.2),
               g=(100.0, 100.5, 101.0, 101.5, 102.0, 102.5), ga=(100.3, 101.8, 104.0, 106.0)):
    row = {f'UNEMP{k}': v for k, v in zip('123456', u)} | {f'UNEMP{k}': v for k, v in zip('ABCD', ua)}
    row |= {f'CPI{k}': v for k, v in zip('123456', c)} | {f'CPI{k}': v for k, v in zip('ABC', ca)}
    return row | {f'RGDP{k}': v for k, v in zip('123456', g)} | {f'RGDP{k}': v for k, v in zip('ABCD', ga)}


def workbook(rows):
    """A stand-in for the survey's workbook, laid out as the Philadelphia Fed lays it out."""
    import io, openpyxl
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    for sheet, cols in MI.SPF_SHEETS.items():
        ws = wb.create_sheet(sheet); ws.append(['YEAR', 'QUARTER'] + [sheet + c for c in cols])
        for when, row in rows:
            ws.append([float(when[:4]), float(when[-1])] + [row.get(sheet + c, '#N/A') for c in cols])
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def test_the_survey_is_read_and_checked():
    rows = [('2026Q3', survey_row('2026Q3')), ('2026Q4', survey_row())]
    d = MI.spf_parse(workbook(rows)); assert list(d.index) == ['2026Q3', '2026Q4'] and d.at['2026Q4', 'UNEMPB'] == 4.3 and d.at['2026Q4', 'CPIC'] == 2.2
    old = MI.spf_check(d)
    def refused(rows, why, held=old):
        try: MI.spf_check(MI.spf_parse(workbook(rows)), held)
        except MI.Held as e: assert why in str(e), (why, str(e)); return
        raise AssertionError('should have been held: ' + why)
    refused([('2026Q3', survey_row('2026Q3')), ('2026Q4', dict(survey_row(), CPI3='#N/A'))], 'lacks CPI3')
    refused([('2026Q3', survey_row('2026Q3')), ('2026Q4', dict(survey_row(), UNEMP2=42.0))], 'outside')
    refused([('2026Q3', survey_row('2026Q3'))], 'older than')
    refused([('2026Q4', survey_row()), ('2027Q1', survey_row('2027Q1'))], 'are gone')
    refused([('2026Q3', dict(survey_row('2026Q3'), RGDP4=120.0)), ('2026Q4', survey_row())], 'changed')
    MI.spf_check(MI.spf_parse(workbook(rows + [('2027Q1', survey_row('2027Q1'))])), old)      # a new survey passes
    root = tempfile.mkdtemp(); S = series(); fred = lambda sid, start: download(sid, S[sid] if sid in S else extra()[sid])
    assert 'the survey of 2026Q4' in MI.refresh(root, fred, TODAY, read_spf=lambda: workbook(rows)) and MI.spf_load(root).equals(MI.spf_load(root))
    try: MI.refresh(root, fred, TODAY, read_spf=lambda: b'not a workbook'); raise AssertionError('a broken workbook is reported')
    except MI.Held as e: assert 'Survey of Professional Forecasters' in str(e)
    assert list(MI.spf_load(root).index) == ['2026Q3', '2026Q4'], 'and the surveys held stay'


def extra(end='2026-10-01', q_end='2026-07-01'):
    """The two series the estimate needs besides the study's: prices seasonally adjusted, and the population."""
    return {'CPIAUCSL': months('1947-01-01', end, lambda i: 20 * 1.0025 ** i), 'B230RC0Q173SBEA': quarters('1947-01-01', q_end, lambda i: 145000 * 1.003 ** i)}


def test_the_survey_fills_its_years():
    P = MI.survey_paths(survey_row(), '2026Q4'); q = MI.qi
    assert P['last'] == 2028 and all(q(Y, k) in P[v] for v in 'UCG' for Y in (2027, 2028) for k in range(1, 5)), 'prices have no figure for a fourth year, so 2028 is the last year reached'
    assert abs(sum(P['U'][q(2028, k)] for k in range(1, 5)) / 4 - 4.4) < 1e-9, "unemployment averages the year to the survey's figure for it"
    f = 1.0
    for k in range(1, 5): f *= (1 + P['C'][q(2028, k)] / 100) ** 0.25
    assert abs(100 * (f - 1) - 2.2) < 1e-9, 'prices rise fourth quarter on fourth quarter as the survey has them'
    assert abs(sum(P['G'][q(2028, k)] for k in range(1, 5)) / 4 - 104.0) < 1e-6, "output averages the year to the survey's level for it"
    assert P['U'][q(2027, 3)] == 4.3 and P['C'][q(2026, 4)] == 2.8, "the survey's own quarters are kept as they are"
    assert MI.survey_paths(dict(survey_row(), UNEMPC=float('nan')), '2026Q4')['last'] == 2027, 'a year it gives no figure for is not reached'


def test_the_estimate_puts_official_figures_first():
    S = series() | extra(); D = MI.as_dicts(S); P = MI.survey_paths(survey_row(), '2026Q4')
    e = MI.estimate(D, P, 2028)
    assert e[2027]['months'] == 0 and e[2028]['quarters'] == 0 and abs(e[2028]['unemployment'] - 4.4) < 1e-9, e
    assert abs(e[2028]['inflation'] - 2.2) < 0.25 and abs(e[2028]['growth'] - (100 * (104.0 / 101.8 - 1) - 100 * (1.003 ** 4 - 1))) < 0.2, e
    S2 = series(end='2028-03-01', gdp_end='2028-01-01') | extra(end='2028-03-01', q_end='2028-01-01'); D2 = MI.as_dicts(S2)
    e2 = MI.estimate(D2, P, 2028); o = MI.estimate(D2, None, 2027)
    assert e2[2027]['months'] == 12 and e2[2028]['months'] == 3 and e2[2028]['quarters'] == 1, e2
    assert abs(e2[2027]['misery'] - o[2027]['misery']) < 1e-9, 'a year whose figures are out is official, whatever the survey says'
    mar = [S2['UNRATE'][pd.Timestamp(2028, m, 1)] for m in (1, 2, 3)]
    assert abs(e2[2028]['unemployment'] - (sum(mar) + 3 * 4.3 + 3 * 4.3 + 3 * (4 * 4.4 - 4.3 - 4.3 - (4.4 * 4 - 4.3 - 4.3) / 2)) / 12) < 1.0
    assert MI.estimate(D, MI.survey_paths(survey_row(ca=(2.9, 2.5, float('nan'))), '2026Q4'), 2028) is None, 'a survey that does not reach the year gives no estimate'
    assert MI.estimate(D, None, 2028) is None


def test_chances_and_the_final_call():
    pm, pg, pl = MI.chances(-0.9, -0.3, 1.4, 2.4, -0.47)
    assert abs(pm - MI.phi(0.9 / 1.4)) < 1e-12 and abs(pg - MI.phi(-0.3 / 2.4)) < 1e-12 and 0.05 < pl < 0.4
    assert MI.chances(0.0, 0.0, 1.0, 1.0, 0.0)[:2] == (0.5, 0.5)
    *_, combos = MI.chances(-0.9, -0.3, 1.4, 2.4, -0.47, combos=True)
    assert abs(sum(combos.values()) - 1) < 1e-9 and abs(combos['neither'] - pl) < 1e-9 and abs(combos['both'] + combos['misery_only'] - pm) < 1e-3, combos
    assert MI.chances(0.3, 0.2, 0.0, 0.0, 0.0, combos=True)[3] == {'both': 0.0, 'misery_only': 0.0, 'growth_only': 1.0, 'neither': 0.0}, 'final figures: one combination for certain'
    # the combinations as published still add up to one: rounded one by one, these would come to 1.001
    raw = {'both': 0.3618, 'misery_only': 0.3007, 'growth_only': 0.0866, 'neither': 0.2509}
    assert round(sum(round(v, 3) for v in raw.values()), 3) == 1.001
    assert MI.shares(raw) == {'both': 0.362, 'misery_only': 0.301, 'growth_only': 0.086, 'neither': 0.251} and abs(sum(MI.shares(raw).values()) - 1) < 1e-9
    assert MI.shares({'both': 0.0, 'misery_only': 0.0, 'growth_only': 1.0, 'neither': 0.0}) == {'both': 0.0, 'misery_only': 0.0, 'growth_only': 1.0, 'neither': 0.0}
    assert abs(sum(MI.shares(combos).values()) - 1) < 1e-9 and all(abs(MI.shares(combos)[k] - combos[k]) < 1e-3 for k in combos)
    # the record under each combination, read as a chance; the chance of keeping the White House weighs them
    rows = [{'year': y, 'won': w, 'calls': {'misery': m, 'growth': g}} for y, w, m, g in
            [(1, True, True, True), (2, True, True, True), (3, False, True, True), (4, False, False, False), (5, False, False, False), (6, True, False, False), (7, False, True, False)]]
    rec, base = MI.by_signals(rows)
    assert base == 3 / 7 and rec['both']['won'] == 2 and rec['both']['n'] == 3 and abs(rec['both']['rate'] - (2 + MI.SHRINK * 3 / 7) / (3 + MI.SHRINK)) < 1e-12
    assert rec['growth_only']['n'] == 0 and abs(rec['growth_only']['rate'] - 3 / 7) < 1e-12, 'a combination never seen takes the overall rate'

    assert MI.chances(0.2, -0.1, 0.0, 0.0, 0.0) == (0.0, 0.0, 1.0), 'final figures: no chance about it'
    assert MI.chances(-0.2, 0.1, 0.0, 0.0, 0.0) == (1.0, 1.0, 0.0)
    rows = [{'year': 2000 + i % 9, 'h': 24, 'em': (-1) ** i * 1.0, 'eg': (-1) ** (i // 2) * 2.0} for i in range(40)]
    sp = MI.spread(rows, 26); assert abs(sp['misery'] - 1.0) < 1e-9 and abs(sp['growth'] - 2.0) < 1e-9 and sp['n'] == 40 and sp['years'] == 9
    assert MI.spread(rows, 12) is None, 'nothing made that far ahead: no spread'
    # the year's figures all out: the call is final and read as the rules read it, from the rounded figures
    S = series(end='2028-12-01', gdp_end='2028-10-01') | extra(end='2028-12-01', q_end='2028-10-01')
    spf = MI.spf_parse(workbook([('2026Q4', survey_row())]))
    N = MI.standing(S, spf, 2028, 'R')
    a, b = N['years']['2027'], N['years']['2028']
    assert N['status'] == 'final' and N['final'] == {'misery': True, 'growth': True} and N['ahead'] == {'misery': 0, 'growth': 0}
    assert N['lean']['misery'] == (b['misery'] <= a['misery']) and N['lean']['growth'] == (b['growth'] > a['growth'])
    assert {N['years'][y]['months'] for y in N['years']} == {12} and {N['years'][y]['quarters'] for y in N['years']} == {4}


def test_the_model_adds_time_for_change_and_approval_to_the_rules():
    path = os.path.join(tempfile.mkdtemp(), 'f.json')
    json.dump({'approval_open': 0.25, 'inputs': {'net_approval': -20.0, 'approval_allowance': 15.0, 'june_approval': None}}, open(path, 'w'))
    assert MI.approval_now(path) == {'now': -20.0, 'sd': 7.5, 'final': False}, "today's figure, with the forecast's allowance as far as it is still open"
    json.dump({'approval_open': 0.0, 'inputs': {'net_approval': -20.0, 'approval_allowance': 15.0, 'june_approval': -18.0}}, open(path, 'w'))
    assert MI.approval_now(path) == {'now': -18.0, 'sd': 0.0, 'final': True} and MI.approval_now(path + '.missing') is None
    # past elections where approval decided: a low figure pulls the chance down, a high one up, a figure that can still move says less
    calls = [(True, True), (True, False), (False, True), (False, False)]
    rows = [{'year': 1952 + 4 * i, 'party': 'D' if i % 2 else 'R', 'won': i % 3 != 0, 'term1': i % 2, 'juneapp': (25.0 if i % 3 != 0 else -25.0) + i,
             'calls': {'misery': calls[i % 4][0], 'growth': calls[i % 4][1]}} for i in range(16)]
    combos = {'both': 0.4, 'misery_only': 0.3, 'growth_only': 0.1, 'neither': 0.2}
    low = MI.model(rows, combos, 2016, 'R', {'now': -30.0, 'sd': 0.0, 'final': True}); high = MI.model(rows, combos, 2016, 'R', {'now': 30.0, 'sd': 0.0, 'final': True})
    wide = MI.model(rows, combos, 2016, 'R', {'now': -30.0, 'sd': 40.0, 'final': False})
    assert low['p'] < wide['p'] < high['p'] and wide['p'] < 0.5, (low['p'], wide['p'], high['p'])
    assert low['test']['n'] == 16 and low['test']['right'] == 16 - len(low['test']['missed']) and low['test']['to_winner'] > 0.5
    assert low['overall'] == {'won': sum(r['won'] for r in rows), 'n': 16} and low['record']['both']['n'] == 4
    assert MI.model(rows, combos, 2016, 'R', None) is None and MI.model(rows, combos, 2016, None, {'now': 0.0, 'sd': 0.0, 'final': True}) is None
    # time for change for the next election is read from the results: the party in power won the last one; did it win the one before?
    two = [dict(rows[0], year=2008, party='D', won=False), dict(rows[1], year=2012, party='R', won=True)]          # Republicans won 2008 and 2012
    one = [dict(rows[0], year=2008, party='R', won=False), dict(rows[1], year=2012, party='D', won=False)]          # Democrats won 2008, Republicans 2012
    ap = {'now': 0.0, 'sd': 0.0, 'final': True}
    assert MI.model(rows[2:] + two, combos, 2016, 'R', ap)['terms'] == 2 and MI.model(rows[2:] + one, combos, 2016, 'R', ap)['terms'] == 1
    J = MI.build(out=None); N = J['next']
    if N.get('model'):
        Mo = N['model']; assert Mo['terms'] == 1 and Mo['first_term']['n'] + Mo['longer']['n'] == J['record']['n'] and 0 < Mo['p'] < 1
        assert Mo['test']['right'] >= J['record']['growth'] - 1 and Mo['test']['brier'] < 0.15, 'on past elections the model does better than the rules alone'


def test_the_estimate_is_logged_when_it_moves():
    path = os.path.join(tempfile.mkdtemp(), 'log.csv')
    N = {'year': 2028, 'status': 'estimate', 'survey': '2026Q4', 'through': {'prices': '2026-10', 'output': '2026-07'},
         'years': {'2027': {'misery': 7.4, 'growth': 2.2}, '2028': {'misery': 6.5, 'growth': 1.9}}, 'lean': {'misery': True, 'growth': False, 'loss_rule': False},
         'chance': {'misery': 0.74, 'growth': 0.55, 'loss_rule': 0.8}}
    MI.log(path, N, '2026-11-29'); MI.log(path, N, '2026-11-30')
    assert len(pd.read_csv(path)) == 1, 'an estimate that did not move adds nothing'
    N2 = json.loads(json.dumps(N)); N2['chance']['misery'] = 0.7; MI.log(path, N2, '2026-11-30')
    N3 = json.loads(json.dumps(N2)); N3['through']['prices'] = '2026-11'; MI.log(path, N3, '2026-11-30')
    L = pd.read_csv(path); assert list(L.date) == ['2026-11-29', '2026-11-30'] and L.prices_through.iloc[-1] == '2026-11', 'one line a day, the latest'


def test_the_record_built_from_the_figures_in_hand():
    J = MI.build(out=None); R, K = J['rows'], J['record']
    assert R[0]['year'] == 1952 and K['first'] == 1952 and K['n'] == len(R) >= 19 and [r['year'] for r in R] == list(range(1952, K['last'] + 1, 4)), 'every election from 1952'
    for k in ('misery', 'growth', 'positive'):
        assert K[k] == K['n'] - len(K['misses'][k]) and all(isinstance(r['calls'][k], bool) for r in R)
    assert K['agree']['n'] + len(K['disagree']['years']) == K['n'] and K['loss_rule']['lost'] + len(K['loss_rule']['exceptions']) == len(K['loss_rule']['years'])
    assert K['lesson']['n'] == sum(1 for r in R if 1960 <= r['year'] <= 2016) == 15 and K['outside']['years'] == [r['year'] for r in R if not 1960 <= r['year'] <= 2016]
    by = {r['year']: r for r in R}
    assert not by[2000]['won'] and by[2000]['most_votes'] and not by[2016]['won'] and by[2016]['most_votes'], 'the Electoral College decides who kept the White House'
    assert by[1956]['party'] == 'R' and by[1956]['nominee'] == 'Eisenhower' and by[2024]['other'] == 'Trump'
    N = J['next']; assert N['year'] == 2028 and N['party'] in ('R', 'D', None) and N['status'] in ('estimate', 'final', 'waiting')
    if N['status'] == 'estimate':
        assert set(N['years']) == {'2027', '2028'} and all(0.5 <= N['chance'][k] <= 1 for k in N['chance']) and N['misses']['n'] >= 8
        assert N['calibration']['misery']['n'] > 300 and 0.5 < N['calibration']['growth']['said'] < 1
        assert abs(sum(N['combos'].values()) - 1) < 1e-6
        Mo = N.get('model')
        if Mo: assert 0 < Mo['p'] < 1 and Mo['overall']['n'] == Mo['test']['n'] == K['n'] and Mo['test']['right'] == K['n'] - len(Mo['test']['missed'])
        assert N['point']['d_misery'] == MI.r1(N['years']['2028']['misery'] - N['years']['2027']['misery'])
    assert json.loads(json.dumps(J)) == J, 'the record is plain JSON'


def test_the_primary_model_and_the_rules_together():
    """The party in power is favored only where the Primary Model and both rules favor it. Stand-in elections, one for
    each way the parts can fall, then the Primary Model's own calls against the published record the primaries study
    keeps."""
    def row(y, won, pm_keeps, misery, growth, pre=None, most_votes=None):
        c = {'misery': misery, 'growth': growth, 'positive': True, 'loss_rule': False}
        pc = dict(c, **(pre or {}))
        return {'year': y, 'party': 'D', 'nominee': f'N{y}', 'other': f'O{y}', 'won': won, 'most_votes': won if most_votes is None else most_votes,
                'calls': c, 'pre': {'calls': pc, 'misery': [5.0, 5.0], 'growth': [2.0, 2.0]}, '_pm': pm_keeps}
    rows = [row(1952, True, True, True, True),                                         # all favor: right
            row(1956, True, True, False, True),                                        # a rule against, won anyway: missed
            row(1960, False, True, True, False),                                       # the rules catch the model
            row(1964, False, False, True, True, pre={'growth': False}),                # the model catches the rules
            row(1996, False, True, True, True, pre={'growth': False}, most_votes=True)]  # all favor, lost; by Election Day the rules turn
    saved = dict(MI.PRIMARY_MODEL), MI.PRIMARY_MODEL_FITTED_MISSES, dict(MI.PRIMARY_MODEL_NEXT)
    try:
        MI.PRIMARY_MODEL.clear(); MI.PRIMARY_MODEL.update({1996: True}); MI.PRIMARY_MODEL_FITTED_MISSES = (1960,)
        MI.PRIMARY_MODEL_NEXT.clear(); MI.PRIMARY_MODEL_NEXT.update({2028: None})
        for r in rows: assert MI.primary_model(r) == r['_pm'], r['year']
        T = MI.together(rows, {'year': 2028, 'party': 'R', 'combos': {'both': 0.381, 'misery_only': 0.3, 'growth_only': 0.1, 'neither': 0.219},
                               'status': 'estimate', 'lean': {'misery': True, 'growth': False}, 'chance': {}, 'done': False})
        K = T['record']
        assert [x['call'] for x in T['rows']] == [True, False, False, False, True]
        assert K['call'] == 3 and K['missed']['call'] == [1956, 1996] and K['pm'] == 3 and K['rules'] == 2
        assert K['caught'] == {'by_rules': [1960], 'by_pm': [1964]}
        assert K['missed']['pre_call'] == [1956] and K['pre_call'] == 4, 'by Election Day the 1996 rules turned against, which was right'
        assert K['published'] == {'first': 1996, 'n': 1, 'call': 0, 'pm': 0} and K['split'] == [1996]
        assert T['next']['pm'] is None and T['next']['rules'] == 0.381 and T['next']['party'] == 'R'
        MI.PRIMARY_MODEL_NEXT[2028] = False
        T = MI.together(rows + [row(2028, False, None, True, True)], {'year': 2028, 'party': 'R', 'combos': {'both': 1.0}, 'status': 'final', 'done': True})
        assert T['next']['pm'] is False and T['rows'][-1]['year'] == 2028 and T['rows'][-1]['call'] is False, 'once entered, the next election is a row'
        assert MI.together([], {}) is None
    finally:
        MI.PRIMARY_MODEL.clear(); MI.PRIMARY_MODEL.update(saved[0]); MI.PRIMARY_MODEL_FITTED_MISSES = saved[1]
        MI.PRIMARY_MODEL_NEXT.clear(); MI.PRIMARY_MODEL_NEXT.update(saved[2])
    # the calls kept here are the published record the primaries study keeps (data/research.json), read for the party in power
    R = json.load(open('data/research.json'))['primary']['published']
    nominee = {r['year']: r['nominee'] for r in MI.elections() if r.get('nominee')}
    for q in R: assert MI.PRIMARY_MODEL[q['year']] == (q['call'] == nominee[q['year']]), q
    assert sorted(MI.PRIMARY_MODEL) == [q['year'] for q in R] and min(MI.PRIMARY_MODEL) == MI.PRIMARY_MODEL_PUBLISHED


if __name__ == '__main__':
    test_a_download_is_read_and_checked(); test_fred_is_read_through_its_api_with_a_key(); test_a_series_that_fails_keeps_its_figures_and_the_rest_are_read(); test_a_year_is_compared_on_the_months_both_have()
    test_the_rules_as_the_lesson_words_them(); test_the_survey_is_read_and_checked(); test_the_survey_fills_its_years(); test_the_estimate_puts_official_figures_first()
    test_chances_and_the_final_call(); test_the_model_adds_time_for_change_and_approval_to_the_rules(); test_the_estimate_is_logged_when_it_moves(); test_the_record_built_from_the_figures_in_hand(); test_the_primary_model_and_the_rules_together()
    print('ok (the figures behind the primaries and economy study: FRED and the survey read and checked, the years compared, the rules, the estimate of the next election and its chances, the record, the Primary Model and the rules together)')
