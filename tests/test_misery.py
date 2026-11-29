"""The misery index study (misery.py): what FRED gives is checked before it is kept, a series that fails keeps the
figures held while the others are still read, a year is compared with the one before on the months both have, each
rule is read off the figures as the lesson words it, and the election year is read as it comes in. Stand-ins for FRED
throughout; the figures in data/economy/ only for the shape of the record built from them.

    python tests/test_misery.py
"""
import datetime, json, os, sys, tempfile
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


def test_a_series_that_fails_keeps_its_figures_and_the_rest_are_read():
    S = series(); root = tempfile.mkdtemp(); asked = []
    def reader(broken=()):
        def read(sid, start):
            asked.append((sid, start)); s = S[sid]
            return download(sid, s[s.index >= '1950-01-01'] if sid in broken else s)
        return read
    assert sorted(MI.refresh(root, reader(), TODAY)) == sorted(S), 'the first reading keeps every series'
    assert {sid for sid, _ in asked} == set(S) and all(start == MI.SERIES[sid][1] for sid, start in asked), 'each series is asked for from its first period'
    kept = {sid: open(os.path.join(root, sid + '.csv')).read() for sid in S}
    assert MI.refresh(root, reader(), TODAY) == [], 'the same figures again change nothing'
    S['CPIAUCNS'] = pd.concat([S['CPIAUCNS'], pd.Series([S['CPIAUCNS'].iloc[-1] * 1.002], index=[pd.Timestamp('2026-11-01')])])
    S['UNRATE'] = pd.concat([S['UNRATE'], pd.Series([4.2], index=[pd.Timestamp('2026-11-01')])])
    try: MI.refresh(root, reader(broken=('UNRATE',)), TODAY); raise AssertionError('a series that fails is reported')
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


def test_the_election_year_is_read_as_it_comes_in():
    S = series(end='2027-12-01', gdp_end='2027-10-01')
    assert MI.so_far(S, 2028) is None, 'nothing of 2028 is out'
    S = series(end='2028-02-01', gdp_end='2027-10-01'); r = MI.so_far(S, 2028)
    assert r['months'] == 2 and r['quarters'] == 0 and r['through'] == '2028-02' and r['now']['growth'] is None and 'growth_call' not in r, r
    assert r['before'] == MI.year_figures(S, 2027) and r['misery_call'] == (r['now']['misery'] <= r['before']['misery'])
    S = series(end='2028-08-01', gdp_end='2028-04-01'); r = MI.so_far(S, 2028)
    assert r['months'] == 8 and r['quarters'] == 2 and r['growth_call'] == (r['now']['growth'] > r['before']['growth']) and 'loss_rule' in r
    t = MI.trailing(series())
    assert t['through'] == '2026-10' and t['output_through'] == '2026-07' and t['skipped'] == ['2025-10'], t
    assert abs(t['now']['growth'] - 100 * (1.005 ** 4 - 1)) < 0.06 and t['calls'] == MI.calls(t['before'], t['now'])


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
    N = J['next']; assert N['year'] == 2028 and N['party'] in ('R', 'D', None) and N['trailing']['now']['misery'] is not None
    assert json.loads(json.dumps(J)) == J, 'the record is plain JSON'


if __name__ == '__main__':
    test_a_download_is_read_and_checked(); test_a_series_that_fails_keeps_its_figures_and_the_rest_are_read(); test_a_year_is_compared_on_the_months_both_have()
    test_the_rules_as_the_lesson_words_them(); test_the_election_year_is_read_as_it_comes_in(); test_the_record_built_from_the_figures_in_hand()
    print('ok (the misery index study: FRED read and checked, the years compared, the rules, the election year, the record)')
