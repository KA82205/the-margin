"""The Research tab's study of the early leaders in the nomination races (frontrunners.py, tools/make_frontrunners.py,
research.py): the rules that read the polls, the record they make, and the daily reading of the 2028 races, replayed from
a trimmed copy of the Wikipedia pages it reads (tests/fixtures/primary_polls_2028.json, with the national table of 1992's
Democratic race).

    python tests/test_frontrunners.py
"""
import csv, datetime, json, os, sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, HERE)
os.chdir(HERE)
import frontrunners as F                                                        # noqa: E402

D = datetime.date
FX = json.load(open('tests/fixtures/primary_polls_2028.json'))
PAGE = {p: F.page_title(p) for p in ('D', 'R')}


def test_dates_shares_and_names():
    cases = {'Dec 28, 2006 – Jan 3, 2007': (2007, 1, 3), 'Sep. 1991': (1991, 9, 15), 'January 31 – February 3': (None, 2, 3), '2026-11-30': (2026, 11, 30),
             'Nov 14–17, 2026': (2026, 11, 17), 'Feb. 2, 1992': (1992, 2, 2), '29 November – 2 December 2026': (2026, 12, 2), 'October 2025': (2025, 10, 15)}
    for text, want in cases.items(): assert F.end_parts(text) == want, (text, F.end_parts(text))
    assert F.end_parts('Gallup') is None and F.end_date('January 31 – February 3', 2016) == D(2016, 2, 3), 'a date with no year takes the one given'
    assert F.share('46%') == 46 and F.share('12.5%') == 12.5 and F.share('<1%') == 0.5 and F.share('—') is None and F.share('?') is None and F.share('') is None
    assert F.key('Hillary Rodham Clinton') == F.key('Clinton') == 'Clinton' and F.key('Kamala Harris (D)') == 'Harris' and F.key('Biden[a]') == 'Biden'
    assert F.key('Donald Trump Jr.') == 'Trump Jr.' != F.key('Donald Trump') and F.key('Robert F. Kennedy Jr.') == 'Kennedy Jr.', 'a son is not his father'
    assert F.key('Tom Bradley') != F.key('Bill Bradley'), 'two candidates of one race with one surname'
    sh, names = F.parse_shares('Bob Dole 49; Phil Gramm 13; Carol Moseley Braun 0.5')
    assert sh == {'Dole': 49, 'Gramm': 13, 'Braun': 0.5} and names['Braun'] == 'Carol Moseley Braun'
    assert F.format_shares({'shares': sh, 'names': names}) == 'Bob Dole 49; Phil Gramm 13; Carol Moseley Braun 0.5', 'written back largest first'


def test_the_polls_of_a_page():
    d, r = (F.polls(FX[PAGE[p]]['text'], 2026) for p in ('D', 'R'))
    assert len(d) == 123 and len(r) == 122 and d[0]['date'] == D(2024, 1, 18) and d[-1]['date'] == r[-1]['date'] == D(2026, 12, 2)
    assert d[-1]['pollster'] == 'Zogby Analytics' and d[-1]['shares']['Harris'] == 30.8 and d[-1]['shares']['Newsom'] == 14.3
    assert r[-1]['shares']['Vance'] == 45 and r[-1]['shares']['Rubio'] == 21 and r[-1]['names']['Kennedy Jr.'] == 'Robert F. Kennedy Jr.'
    assert not any(F.AVERAGERS.search(p['pollster']) for p in d + r), 'no polling average is read as a poll'
    assert all(len(p['shares']) >= 2 for p in d + r) and len({(p['date'], p['pollster'].lower()[:25]) for p in d}) == len(d), 'each poll once'
    old = F.polls(FX['1992 Democratic Party presidential primaries']['text'], 1991)
    assert [str(p['date']) for p in old] == ['1991-09-15', '1991-11-15', '1992-01-15', '1992-01-15', '1992-02-02', '1992-02-22'], 'month-only dates: the middle of the month'
    assert old[4]['shares'] == {'Brown': 21, 'Clinton': 42, 'Harkin': 9, 'Kerrey': 10, 'Tsongas': 9} and old[3]['shares'] == {'Clinton': 22, 'Tsongas': 10}, 'a cell with a question mark is no share'


def test_the_leader_at_a_stage():
    old = F.polls(FX['1992 Democratic Party presidential primaries']['text'], 1991)
    eve = F.stage(old, '1992-02-10', 0, 45)
    assert eve['n'] == 2 and eve['leader'] == 'Clinton' and eve['share'] == 29.5 and eve['second'] == 'Brown' and eve['lead'] == 8.5, 'the poll of two names is left out beside fuller ones'
    p = lambda day, **sh: {'date': D(2027, 1, day), 'shares': sh, 'names': {}}
    st = F.stage([p(1, A=40, B=30, C=5), p(2, A=20, B=30, C=5), p(3, X=60, B=25, C=5), p(4, X=60, B=25, C=5)], '2027-01-10', 0, 45)
    assert st['leader'] == 'B' and st['second'] == 'C', 'a leader must be named in more than half of the polls: A and X in half only'
    two = F.stage([p(1, A=55, B=40), p(2, A=50, B=45)], '2027-01-10', 0, 45)
    assert two['leader'] == 'A' and two['n'] == 2 and two['lead'] == 10, 'a race of two, with no fuller poll: its polls count'
    assert F.stage([p(1, A=50, B=40, C=5)], '2027-01-10', 10, 20)['leader'] is None, 'no poll in the window, no leader'


def test_the_daily_reading_of_2028():
    get = lambda t: FX[t]
    got = F.live('2026-12-11', get)
    d, r = got['D'], got['R']
    assert (d['leader'], d['name'], d['share'], d['second'], d['lead'], d['n'], d['last']) == ('Harris', 'Kamala Harris', 19.9, 'Newsom', 6.8, 17, '2026-12-02')
    assert (r['leader'], r['name'], r['share'], r['second'], r['lead'], r['n']) == ('Vance', 'JD Vance', 33.7, 'Rubio', 4.3, 15)
    assert d['means'][0] == ['Harris', 'Kamala Harris', 19.9, 17] and len(d['means']) <= 8
    ys = d['stages']['year']
    assert list(d['stages']) == ['year'] and (ys['opens'], ys['closes'], ys['done']) == ('2026-11-23', '2027-03-23', False), 'only the year-out window has opened'
    assert (ys['n'], ys['leader'], ys['share'], r['stages']['year']['leader']) == (4, 'Harris', 23.1, 'Vance')
    later = F.live('2027-08-01', get)
    assert later['D']['stages']['year']['done'] and 'six' in later['D']['stages'] and 'eve' not in later['D']['stages'], 'by August 2027 the year-out window has closed and the six-month one opened'
    assert set(got['pages']) == set(PAGE.values()) and got['first'] == F.FIRST_2028
    try: F.live('2026-12-11', lambda t: {'title': t, 'text': '<p>no table</p>'}); raise AssertionError('a page with no polls must fail the reading')
    except ValueError: pass


def test_a_reading_is_shown_once_it_has_stood_a_day():
    got = F.live('2026-12-11', lambda t: FX[t])
    one = F.step(None, '2026-12-10', got); assert one['shown'] is None, 'one day is not enough'
    again = F.step(one, '2026-12-10', got); assert again['shown'] is None, 'nor twice on one day'
    two = F.step(one, '2026-12-11', got); assert two['shown']['D']['leader'] == 'Harris' and two['shown']['read'] == '2026-12-11'
    moved = dict(got, R=dict(got['R'], leader='Rubio'))
    three = F.step(two, '2026-12-12', moved); assert three['shown'] == two['shown'] and three['seen']['R'] == {'leader': 'Rubio', 'since': '2026-12-12'}, 'a new leader waits a day; the last reading stays'
    four = F.step(three, '2026-12-13', moved); assert four['shown']['R']['leader'] == 'Rubio'


def test_the_record():
    rec, extra = F.record(), F.extra_polls()
    assert sorted(rec) == sorted(F.RACES), 'every open race since 1972 has polls in the record'
    for race, ps in rec.items():
        first = D.fromisoformat(F.RACES[race][1])
        assert all(0 <= (first - p['date']).days <= F.SPAN for p in ps), race
        assert all(len(p['shares']) >= 2 and not F.AVERAGERS.search(p['pollster']) for p in ps), race
    rows = list(csv.DictReader(open(F.RECORD, encoding='utf-8')))
    assert all(int(r['days_before']) == (D.fromisoformat(F.RACES[(int(r['year']), r['party'])][1]) - D.fromisoformat(r['date'])).days for r in rows)
    assert sum(len(v) for v in extra.values()) == 50 and sorted(extra) == [(1996, 'R'), (2000, 'D'), (2004, 'D')]
    assert all(p['source'].startswith('https://') for v in extra.values() for p in v), 'every poll from outside Wikipedia gives its source'
    srcs = {(int(r['year']), r['party'], r['date'], r['pollster']): r['source'] for r in rows}
    assert all(srcs.get((y, pt, str(p['date']), p['pollster'])) == p['source'] for (y, pt), v in extra.items() for p in v), 'each kept with its source'
    assert all(r['source'].startswith('Wikipedia: ') for r in rows if (int(r['year']), r['party']) not in extra)


def test_the_study_matches_the_record():
    Q = json.load(open('data/research.json'))['frontrunners']; rec = F.record()
    assert Q['n_races'] == len(F.RACES) == 18 and Q['polls'] == sum(len(v) for v in rec.values())
    for r in Q['races']:
        race = (r['year'], r['party']); st = F.stages(rec[race], r['first'])
        for k, s in r['stages'].items():
            assert s['n'] == st[k]['n'] and s.get('leader') == st[k]['leader'], (race, k)
            if s['n']: assert s['won'] == (s['leader'] == F.RACES[race][0]) and abs(s['share'] - st[k]['share']) < 0.051, (race, k)
    y = Q['stages']['year']; assert (y['all']['won'], y['all']['n'], y['share40']['won'], y['share40']['n']) == (10, 17, 7, 7)


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'): f()
    print('ok (early leaders: dates, shares and names, the polls of a page, the leader at a stage, the record, the daily reading of 2028 replayed, a reading shown once it has stood a day)')
