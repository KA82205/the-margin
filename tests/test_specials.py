"""The Research tab's study of special elections (specials.py, tools/make_specials.py, research.py): the rules that read a
special, the record they make, and the daily reading of the specials held since the last November election, replayed on
2026 from a trimmed copy of the Wikipedia pages it reads (tests/fixtures/specials_2026.json).

    python tests/test_specials.py
"""
import datetime, json, os, sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, HERE)
os.chdir(HERE)
import pandas as pd                                                             # noqa: E402
import specials as SP                                                           # noqa: E402

D = datetime.date


def test_the_round_that_counts():
    general = [('A', 'D', 47.0), ('B', 'R', 52.0), ('C', 'O', 1.0)]
    assert SP.pick([general])[:2] == (0, 100 * 47 / 99), 'a general election: the Democrats\' share of the two parties\' votes'
    first = [('A', 'R', 40.0), ('B', 'R', 25.0), ('C', 'D', 20.0), ('E', 'D', 15.0)]
    runoff = [('A', 'R', 52.0), ('C', 'D', 48.0)]
    assert SP.pick([first, runoff])[0] == 1, 'a runoff between the parties counts, not the first round'
    assert SP.pick([first, [('A', 'R', 60.0), ('B', 'R', 40.0)]]) is None, 'two Republicans in front in every round: left out'
    combined = [('A', 'R', 62.1), ('B', 'D', 18.5), ('C', 'D', 17.3), ('E', 'R', 1.2)]
    i, share, *_ = SP.pick([combined]); assert i == 0 and abs(share - 100 * 35.8 / 99.1) < 1e-9, 'an all-party round that settled the seat: every candidate of each party'
    assert SP.pick([[('A', 'D', 48.3), ('B', 'O', 46.0), ('C', 'R', 5.7)]]) is None, 'a third party in second place (New York\'s 23rd, 2009): left out'
    assert SP.pick([[('A', 'D', 100.0)]]) is None and SP.pick([]) is None


def test_the_election_a_special_leads_up_to():
    assert SP.general(2018) == D(2018, 11, 6) and SP.general(2026) == D(2026, 11, 3) and SP.general(2028) == D(2028, 11, 7)
    assert SP.cycle(D(2017, 4, 11)) == (2018, False) and SP.cycle(D(2018, 8, 7)) == (2018, False)
    assert SP.cycle(D(2018, 11, 6)) == (2018, True), 'held with the November election'
    assert SP.cycle(D(2020, 12, 1)) == (2022, False) and SP.cycle(D(2027, 1, 5)) == (2028, False), 'after an election: the next one'


def test_the_lean_is_the_lines_the_special_was_held_on():
    assert SP.lean_page(2018, 'KS') == 2018 and SP.lean_page(2018, 'PA') == 2016, 'Pennsylvania drew new lines for 2018'
    assert SP.lean_page(2022, 'TX') == 2020 and SP.lean_page(2012, 'NY') == 2010, 'every state drew new lines for 2012 and 2022'
    assert SP.lean_page(2002, 'VA') == 1998 and SP.lean_page(2000, 'CA') == 1998 and SP.lean_page(2004, 'KY') == 2006, 'pages with no lean: the nearest on the same lines'
    assert SP.lean_page(2026, 'TN', {'TN', 'TX'}) == 2024 and SP.lean_page(2026, 'VA', {'TN', 'TX'}) == 2026


def test_the_list_and_the_pages():
    fx = json.load(open('tests/fixtures/specials_2026.json'))
    rows = SP.list_rows(fx[SP.LIST]['text'])
    by = {(r['state'], r['district'], r['date']): r for r in rows}
    fl = by[('FL', 1, D(2025, 4, 1))]; assert fl['held_by'] == 'R' and fl['won_by'] == 'R' and fl['title'] == "2025 Florida's 1st congressional district special election"
    assert by[('TX', 18, D(2026, 1, 31))]['title'].startswith('2025–26 Texas'), 'the date of the last round'
    ok = [r for r in rows if r['state'] == 'OK']; assert len(ok) == 1 and ok[0]['date'] is None and ok[0]['title'] is None, 'a vacancy with no date set'
    assert all(r['date'] is None or r['date'] > SP.general(2024) for r in SP.list_rows(fx[SP.LIST]['text'], after=SP.general(2024)))
    page = fx["2025 Florida's 6th congressional district special election"]['text']
    rounds, note = SP.rounds_from_page(page, 'FL', 6)
    assert note is None and len(rounds) == 1 and SP.pick(rounds)[4:] == ('Josh Weil', 'Randy Fine'), 'the primaries are not rounds, and a box\'s mistaken title does not lose it'
    shared = '{| class="wikitable"\n|-\n! {{ushr|NY|13|X}}\n| [[Susan Molinari]]\n| Republican\n| 1990\n| Incumbent resigned.\n| {{Plainlist |\n* {{Aye}} [[Vito Fossella]] (Republican) 61.31%\n* [[Eric N. Vitaliano]] (Democratic) 38.69%\n}}\n|}' + \
             '{{Election box begin | title = New Mexico\'s 3rd congressional district special election}}{{Election box candidate with party link | party = Republican Party (United States) | candidate = Bill Redmond | votes = 43,559}}{{Election box candidate with party link | party = Democratic Party (United States) | candidate = Eric Serna | votes = 40,542}}{{Election box end}}'
    rounds, _ = SP.rounds_from_page(shared, 'NY', 13, shared=True)
    assert SP.pick(rounds)[1] == 38.69, 'a page about several races: the district\'s row of the table, not another district\'s box'
    assert SP.rounds_from_page(page, 'AK', 0) == ([], 'a ranked-choice count')
    assert SP.clean('[[James Gallagher (California politician)') == 'James Gallagher' and SP.name('MT', 0) == "Montana's at-large" and SP.name('NY', 23) == "New York's 23rd"


def test_the_daily_reading_replayed_on_2026():
    fx = json.load(open('tests/fixtures/specials_2026.json'))
    get = lambda ts: {t: fx[t] for t in ts if t in fx}
    r = SP.live('2026-10-01', get, year=2026)
    read = {s['name']: s for s in r['held'] if 'points' in s}
    assert len(r['held']) == 11 and len(read) == 8, [s['name'] for s in r['held']]
    assert abs(sum(s['points'] for s in read.values()) / 8 - 56.89) < 0.01, 'the specials of 2025-26 point to 56.9%, as in the record'
    assert read["Tennessee's 7th"]['redrawn'] and read["Tennessee's 7th"]['lean'] == -10, 'Tennessee redrew for 2026: the lean of the lines the special was held on'
    assert read["Georgia's 14th"]['round'] == 'runoff' and read["California's 1st"]['dem'] == 'Audrey Denney'
    left = {s['name']: s['left_out'] for s in r['held'] if 'points' not in s}
    assert set(left) == {"Texas's 18th", "California's 14th", "Georgia's 13th"}, 'two Democrats in front in every round'
    assert [c['name'] for c in r['coming']] == ["Oklahoma's 1st"]
    rec = pd.read_csv('data/specials/specials.csv'); rec = rec[(rec.cycle == 2026) & rec.points.notna()].set_index('name')
    assert all(abs(rec.points[n] - s['points']) < 0.01 for n, s in read.items()), 'the daily reading and the record read the same specials the same way'
    early = SP.live('2025-05-01', get, year=2026)
    assert [s['name'] for s in early['held']] == ["Florida's 1st", "Florida's 6th"] and "Virginia's 11th" in [c['name'] for c in early['coming']]


def test_a_reading_is_shown_once_it_has_stood_a_day():
    one = lambda share, **k: {'held': [dict({'date': '2027-03-02', 'name': "Oklahoma's 1st", 'cycle': 2028, **({'share': share, 'points': share + 27} if share is not None else {})}, **k)], 'coming': [], 'pages': {}}
    a = SP.step(None, '2027-03-03', one(31.0)); assert a['shown'] == [], 'not on the first day'
    b = SP.step(a, '2027-03-03', one(31.2)); assert b['shown'] == [], 'nor twice on the same day'
    c = SP.step(b, '2027-03-04', one(31.4)); assert len(c['shown']) == 1 and c['shown'][0]['share'] == 31.4, 'the same reading the next day: shown, as read today'
    d = SP.step(c, '2027-03-05', one(45.0)); assert d['shown'][0]['share'] == 31.4, 'a reading that jumps waits a day; the one shown stays'
    e = SP.step(d, '2027-03-06', one(45.1)); assert e['shown'][0]['share'] == 45.1
    f = SP.step(e, '2027-03-07', {'held': [], 'coming': [], 'pages': {}}); assert len(f['shown']) == 1, 'missing from the list for a day: kept'
    g = SP.step(f, '2027-03-08', {'held': [], 'coming': [], 'pages': {}}); assert g['shown'] == [], 'missing two days running: gone'
    h = SP.step(None, '2027-03-03', one(None, left_out='no results yet')); h = SP.step(h, '2027-03-04', one(None, left_out='no results yet'))
    assert h['shown'][0]['left_out'] == 'no results yet'


def test_the_study_matches_the_record():
    R = json.load(open('data/research.json'))['specials']
    rec = pd.read_csv('data/specials/specials.csv'); used = rec[rec.points.notna()]
    assert R['n'] == len(used) == 99 and R['same_day'] == int((rec.left_out == 'held with the November election').sum()) == 21
    for c in R['cycles']:
        g = used[used.cycle == c['year']]
        assert c['n'] == len(g) and abs(c['mean'] - g.points.mean()) < 0.006, c['year']
    assert all((used.share - used.lean - used.points).abs() < 0.011), 'points to: the share less the lean'
    nf = pd.read_csv('data/senate/national_fundamentals.csv').set_index('year')
    assert all(abs(c['result'] - nf.house_vote_dem[c['year']]) < 0.006 for c in R['cycles']), 'against the national House vote'
    shown = [s for s in R['specials'] if 'points' in s]; assert len(shown) == 99 and len(R['specials']) == R['held'] == 121


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'): f()
    print('ok (special elections: the round, the lean, the record, the daily reading replayed on 2026, a reading shown once it has stood a day)')
