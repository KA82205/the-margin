"""Issues and leaders (issues.py), the Research tab's study of Andreas Graefe's model and its daily estimate of 2028: the
monthly reports and Gallup's table read as they are laid out, new polls added once and only when they make sense, the
reading in hand, an estimate that takes nothing from the polls until 300 days out and all of it on Election Day, and what
the forecast itself reads of the issues. Nothing here reads the web.

    python tests/test_issues.py
"""
import csv, datetime, json, os, sys, tempfile

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, HERE); os.chdir(HERE)
import issues as I                                                          # noqa: E402
D = datetime.date

HEAD = 'Methodology overview:\nVerasight collected the data for this survey from {}. The sample consists of\n1,528 United States adults ages 18 and above.\n'
NEW = HEAD + 'Party trust on issues\nWhich party do you trust to do a better job handling each issue? (percent of respondents)\nHealth care 58 27 15 31\nWhich party is better on respondent’s top issue\n' + \
    'Which political party would do a better job handling the respondent’s most important prob-\nlem?\nResponse Percent Margin of Error Unweighted n\nThe Democratic Party {} 2.6 780\nThe Republican Party {} 2.4 523\nDon’t know {} 1.9 225\nParty identification\n'
OLD = HEAD + 'Table 43: Which political party do you think will do a better job handling [QID13-\nChoiceGroup-SelectedChoices]?\nResponse Percent Margin of Error Unweighted n\nThe Democratic Party 46 2.5 688\nThe Republican Party 38 2.4 602\nDon’t know 16 1.9 242\nTable 44: Ratings\n'
FIRST = HEAD + 'Table 29: Which political party do you think will do a better job handling [respondent’s most\nimportant problem]?\nResponse Percent Margin of Error Unweighted n\nThe Democratic Party 42 3.1 408\nThe Republican Party 38 3 397\nDon’t know/not sure 20 2.5 195\n'
LEAD = '\nRegardless of how you intend to vote, who do you think would be the stronger leader?\nResponse Percent Margin of Error Unweighted n\nAnn Able, the Democrat 44 2.5 700\nCy Carter, the Republican 47 2.5 710\nNot sure 9 1.5 118\n'


def test_the_monthly_reports_are_read_in_each_layout():
    r = I.report(NEW.format('November 11-13, 2026, the week after the\nNovember 3 midterm elections', 51, 33, 16))
    assert (r['first'], r['last'], r['n'], r['dem'], r['rep'], r['neither'], r['leaders']) == (D(2026, 11, 11), D(2026, 11, 13), 1528, 51, 33, 16, None)
    r = I.report(OLD.format('January 14-20, 2026')); assert (r['last'], r['dem'], r['rep'], r['neither']) == (D(2026, 1, 20), 46, 38, 16)
    r = I.report(FIRST.format('May 1-6, 2025')); assert (r['last'], r['dem'], r['rep'], r['neither']) == (D(2025, 5, 6), 42, 38, 20)
    r = I.report(HEAD.format('June 6-12, 2025') + 'Which party do you trust to do a better job handling each issue?\nHealth care 58 27 15 31\n')
    assert r['last'] == D(2025, 6, 12) and r['dem'] is None and r['rep'] is None, 'a report that does not ask: read, with nothing in it'


def test_dates_across_months_and_years_and_answers_that_make_no_sense():
    assert I.span('data from June 29-July 3, 2027.') == (D(2027, 6, 29), D(2027, 7, 3)) and I.span('data from June 29 to July 3, 2027.') == (D(2027, 6, 29), D(2027, 7, 3))
    assert I.span('data from December 30-January 4, 2028.') == (D(2027, 12, 30), D(2028, 1, 4)) and I.span('data from December 30, 2027-January 4, 2028.') == (D(2027, 12, 30), D(2028, 1, 4))
    assert I.span('data from Feb 18-20, 2026.') == (D(2026, 2, 18), D(2026, 2, 20))
    for bad in (NEW.replace('{}. The', 'an unknown time. The', 1).format(51, 33, 16), NEW.format('March 3-6, 2027', 91, 33, 16), NEW.format('March 3-6, 2027', 41, 33, 5), NEW.format('January 3-April 6, 2027', 51, 33, 16)):
        try: I.report(bad)
        except ValueError: continue
        raise AssertionError('read without a word: ' + bad[60:140])


def test_the_stronger_leader_is_read_only_for_the_two_nominees():
    text = NEW.format('August 14-18, 2028', 47, 42, 11) + LEAD
    assert I.report(text)['leaders'] is None, 'no nominees yet'
    assert I.report(text, ('Ann Able', 'Cy Carter'))['leaders'] == (44, 47) and I.report(text, ('Bo Baker', 'Cy Carter'))['leaders'] is None


def gallup_page(extra=''):
    rows = [f'<tr><td>{y} {m} 5-8</td><td>40</td><td>42</td><td>18</td></tr>' for y in range(2026, 1986, -1) for m in ('Oct', 'Jul', 'Apr', 'Jan')]
    return ('<table><tr><td>Mentions</td></tr></table><table><thead><tr><th></th><th>Republican Party</th><th>Democratic Party</th><th>No difference/Other/No opinion (vol.)</th></tr></thead><tbody><tr><td></td><td>%</td><td>%</td><td>%</td></tr>' +
            extra + ''.join(rows) + '<tr><td>1972 Aug</td><td>28</td><td>34</td><td>38</td></tr><tr><td>1964 Aug 27-Sep 1</td><td>19</td><td>52</td><td>29</td></tr></tbody></table>')


def test_gallups_table():
    g = I.gallup_table(gallup_page('<tr><td>2027 Sep 1-16</td><td>35</td><td>43</td><td>22</td></tr>'))
    assert g[0] == ('1964 Aug 27-Sep 1', D(1964, 9, 1), 19, 52) and g[1] == ('1972 Aug', D(1972, 8, 15), 28, 34) and g[-1] == ('2027 Sep 1-16', D(2027, 9, 16), 35, 43) and len(g) == 163
    try: I.gallup_table('<table><tr><th></th><th>Republican Party</th><th>Democratic Party</th></tr><tr><td>2027 Sep 1-16</td><td>35</td><td>43</td></tr></table>'); assert False, 'a table cut short is refused'
    except ValueError: pass


def uid(n): return f'{n:08d}-0000-4000-8000-000000000000'


def folder(monthly=(), gallup=(('2026 Sep 1-17', '2026-09-17', 33, 44),), leaders=()):
    d = tempfile.mkdtemp()
    I.save('monthly.csv', [dict(zip(I.MONTHLY_FIELDS, m)) for m in monthly], I.MONTHLY_FIELDS, d)
    I.save('gallup.csv', [dict(zip(I.GALLUP_FIELDS, g)) for g in gallup], I.GALLUP_FIELDS, d)
    I.save('leaders.csv', [dict(zip(I.LEADER_FIELDS, x)) for x in leaders], I.LEADER_FIELDS, d)
    return d


def test_new_polls_are_added_once_and_only_when_they_make_sense():
    d = folder([(uid(1), '2026-11-11', '2026-11-13', 1528, 51, 33, 16)], [('2026 Oct 5-8', '2026-10-08', 40, 42)])
    texts = {uid(2): NEW.format('December 9-12, 2026', 48, 36, 16), uid(3): NEW.format('January 13-17, 2027', 49, 35, 16), uid(4): NEW.format('May 13-17, 2027', 49, 35, 16), uid(5): HEAD.format('February 3-6, 2027') + 'No such question'}
    asked = []

    def get(url):
        asked.append(url)
        if url == I.PAGE: return ''.join(f'<a href="https://www.gelliottmorris.com/api/v1/file/{uid(n)}.pdf">x</a>' * 2 for n in (6, 5, 4, 3, 2, 1)).encode()
        if url == I.GALLUP: return gallup_page('<tr><td>2027 Jan 5-8</td><td>37</td><td>45</td><td>18</td></tr>').encode()
        n = url.split('/')[-1][:-4]
        if n == uid(6): raise OSError('no answer')
        return n.encode()
    news, failed = I.refresh('2027-02-10', None, d, get, lambda b: texts[b.decode()])
    m = I.table('monthly.csv', d); by = {r['id']: r for r in m}
    assert set(by) == {uid(1), uid(2 + 1), uid(5)} and by[uid(3)]['dem'] == '49' and by[uid(5)]['dem'] == '', 'four a day, newest first: the one from the future and the one that did not answer are left out, and the one that does not ask is known to have been read'
    assert [r['last'] for r in m] == sorted(r['last'] for r in m) and len(failed) == 2 and any('did not' not in f and uid(6)[:8] in f for f in failed) and I.table('gallup.csv', d)[-1]['last'] == '2027-01-08' and len(I.table('gallup.csv', d)) == 2
    assert any('Gallup, 2027 Jan 5-8: Democrats 45, Republicans 37' in n for n in news) and any('does not ask' in n for n in news)
    asked.clear(); news, _ = I.refresh('2027-02-11', None, d, get, lambda b: texts[b.decode()])
    assert uid(2) in {r['id'] for r in I.table('monthly.csv', d)} and not any(uid(n) in u for u in asked for n in (1, 3, 5)) and len(news) == 1, 'a report read once is not read again'


def test_one_source_that_fails_leaves_the_other_alone():
    d = folder([(uid(1), '2026-11-11', '2026-11-13', 1528, 51, 33, 16)], [('2026 Oct 5-8', '2026-10-08', 40, 42)])
    news, failed = I.refresh('2027-09-30', None, d, lambda url: b'<p>a new page</p>' if url == I.PAGE else gallup_page('<tr><td>2027 Sep 1-16</td><td>35</td><td>43</td><td>22</td></tr>').encode(), None)
    assert len(news) == len(failed) == 1 and 'lists no reports' in failed[0] and I.table('gallup.csv', d)[-1]['dem'] == '43' and len(I.table('monthly.csv', d)) == 1
    news, failed = I.refresh('2027-10-01', None, d, lambda url: (_ for _ in ()).throw(OSError('down')), None)
    assert not news and len(failed) == 2 and len(I.table('gallup.csv', d)) == 2


def test_a_leader_poll_is_kept_with_its_source():
    d = folder([(uid(1), '2026-11-11', '2026-11-13', 1528, 51, 33, 16)])
    get = lambda url: f'/api/v1/file/{uid(2)}.pdf'.encode() if url == I.PAGE else gallup_page().encode() if url == I.GALLUP else b'x'
    news, failed = I.refresh('2028-08-25', ('Ann Able', 'Cy Carter'), d, get, lambda b: NEW.format('August 14-18, 2028', 47, 42, 11) + LEAD)
    r = I.table('leaders.csv', d); assert len(r) == 1 and (r[0]['last'], r[0]['dem'], r[0]['rep']) == ('2028-08-18', '44', '47') and r[0]['source'].endswith(uid(2) + '.pdf') and not failed and any('stronger leader' in n for n in news)


def test_the_reading_in_hand():
    polls = [(D(2027, 1, 10), 40, 60), (D(2027, 3, 1), 50, 50), (D(2027, 5, 1), 60, 40)]
    assert I.in_hand(polls, D(2027, 5, 1), 'R')[0] == 45 and I.in_hand(polls, D(2027, 5, 1), 'D')[0] == 55, 'the average of the last 90 days'
    assert I.in_hand(polls, D(2027, 2, 28), 'R')[0] == 60 and I.in_hand(polls, D(2028, 1, 1), 'R')[0] == 40 and len(I.in_hand(polls, D(2028, 1, 1), 'R')[1]) == 1, 'none after the day itself; else the last one before'
    assert I.in_hand(polls, D(2028, 5, 1), 'R') == (None, []) and I.in_hand(polls, D(2027, 1, 9), 'R') == (None, []), 'none older than a year, none yet'
    assert [I.election(y) for y in (1948, 2000, 2016, 2024, 2028)] == [D(1948, 11, 2), D(2000, 11, 7), D(2016, 11, 8), D(2024, 11, 5), D(2028, 11, 7)]


def test_the_estimate_moves_to_the_polls_over_the_last_300_days():
    base, half = I.start(); assert abs(base - 49.35) < 0.05 and abs(half - 4.28) < 0.02, 'the eight elections since 1952 without a sitting president'
    day = lambda n: I.ELECTION - datetime.timedelta(days=n)
    polls = [(day(k), 60, 40, 'a poll') for k in range(700, -1, -30)]; at = lambda n, ps=polls, ls=(): I.on(day(n), ps, list(ls), base, half)[0]
    full = 100 - (10.844 + 0.465 * 40 + 0.315 * 50)
    for n in (690, 400, 300): assert at(n)['estimate'] == round(100 - base, 3) and abs(at(n)['now'] - full) < 1e-3 and at(n)['weight'] == 0
    assert abs(at(150)['estimate'] - (100 - base + full) / 2) < 1e-3 and at(150)['weight'] == 0.5 and abs(at(0)['estimate'] - full) < 1e-3 and at(0)['weight'] == 1
    assert at(299)['estimate'] > at(300)['estimate'], 'the first day the polls count'
    assert all(abs(at(n)['high'] - at(n)['low'] - 2 * half) < 2e-3 for n in (690, 150, 50, 0)), 'the range keeps its width while only one half is measured'
    led = [(day(k), 45, 55, 'a poll', 'x') for k in range(120, -1, -20)]
    assert abs(at(0, ls=led)['now'] - (100 - (10.844 + 0.465 * 40 + 0.315 * 55))) < 1e-3 and at(0, ls=led)['leaders'] == 45 and at(200, ls=led)['leaders'] is None
    assert abs(at(110, ls=led)['high'] - at(110, ls=led)['low'] - 2 * half) < 2e-3 and abs(at(0, ls=led)['high'] - at(0, ls=led)['low'] - 2 * I.EVE_HALF) < 2e-3 and at(50, ls=led)['high'] - at(50, ls=led)['low'] < 2 * half
    none = at(100, []); assert none['now'] is None and none['issues'] is None and none['estimate'] == round(100 - base, 3), 'no polls: the starting point alone'


def test_the_build_and_its_record():
    d = folder([(uid(1), '2026-10-13', '2026-10-19', 2028, 47, 35, 18), (uid(9), '2026-10-25', '2026-10-28', 1500, '', '', ''), (uid(2), '2026-11-11', '2026-11-13', 1528, 51, 33, 16)], [('2024 Sep 3-15', '2024-09-15', 46, 41), ('2026 Sep 1-17', '2026-09-17', 33, 44)])
    out, hist = os.path.join(d, 'out.json'), os.path.join(d, 'estimates.csv'); lines = lambda: list(csv.DictReader(open(hist)))
    j = I.build('2026-12-23', d, out, hist); assert json.load(open(out)) == j
    assert (j['date'], j['days'], j['polls'], j['weight'], j['counts_from'], j['party']) == ('2026-12-23', 685, 2, 0, '2028-01-12', 'R')
    assert round(j['now'], 1) == 54.3 and round(j['estimate'], 1) == 50.6 and [r['last'] for r in j['readings']] == ['2026-09-17', '2026-10-19', '2026-11-13'], 'only polls since the last election that ask'
    assert j['path'][0]['date'] == '2026-09-17' and j['path'][-1]['date'] == '2026-12-23' and all(a['date'] < b['date'] for a, b in zip(j['path'], j['path'][1:]))
    assert len(lines()) == 1; I.build('2026-12-24', d, out, hist); assert len(lines()) == 1, 'nothing moved: no line'
    I.save('gallup.csv', I.table('gallup.csv', d) + [dict(zip(I.GALLUP_FIELDS, ('2026 Dec 20-26', '2026-12-26', 40, 40)))], I.GALLUP_FIELDS, d)
    I.build('2026-12-27', d, out, hist); assert len(lines()) == 2 and lines()[1]['date'] == '2026-12-27' and lines()[0]['date'] == '2026-12-23'
    I.save('gallup.csv', I.table('gallup.csv', d)[:-1] + [dict(zip(I.GALLUP_FIELDS, ('2026 Dec 20-26', '2026-12-26', 41, 40)))], I.GALLUP_FIELDS, d)
    I.build('2026-12-27', d, out, hist); assert len(lines()) == 2, 'the same day again: its line is replaced'
    a, b = I.build('2028-11-07', d, None, None), I.build('2029-01-20', d, None, None)
    assert a == b and a['date'] == '2028-11-07' and a['days'] == 0, 'after Election Day it stays as it stood that day'
    assert I.build('2026-12-23', folder((), ()), None, None) is None, 'no polls, no estimate'


def test_what_the_forecast_reads_of_the_issues():
    d = folder([(uid(1), '2028-08-14', '2028-08-18', 1500, 44, 40, 16), (uid(2), '2028-09-14', '2028-09-18', 1500, 48, 40, 12), (uid(3), '2028-10-12', '2028-10-16', 1500, 42, 42, 16)], [('2028 Sep 1-17', '2028-09-17', 45, 43)], [('2028-10-01', 'a poll', 40, 60, 'x')])
    r = I.reading('2028-10-20', d); shares = [100 * a / (a + b) for a, b in ((44, 40), (48, 40), (43, 45), (42, 42))]; trust = sum(shares) / 4
    assert abs(r['trust'] - trust) < 1e-3 and abs(r['dem'] - (100 - (10.844 + 0.465 * (100 - trust) + 0.315 * 50))) < 1e-3, 'the average of the last 90 days through his equation, the leaders even whatever their polls say'
    assert [p['last'] for p in r['polls']] == ['2028-08-18', '2028-09-17', '2028-09-18', '2028-10-16'] and r['polls'][1] == {'last': '2028-09-17', 'pollster': 'Gallup', 'dem': 43, 'rep': 45}
    assert [p['last'] for p in I.reading('2028-09-17', d)['polls']] == ['2028-08-18', '2028-09-17'], 'none that had not ended'
    assert I.reading('2028-11-07', d) == I.reading('2029-02-01', d) and I.reading('2026-12-01', d) is None, 'it stands still after Election Day; none without a poll'
    assert I.reading('2026-12-23')['dem'] == I.build('2026-12-23', out=None, history=None)['now'], 'the same figure as the Research tab gives if the vote were held today'


def test_the_study_on_the_page_is_the_record():
    Q = json.load(open('data/research.json'))['issues']; by = {x['days']: x for x in Q['by_days']}
    assert [x['year'] for x in Q['years']] == list(range(1992, 2025, 4)) and (Q['popular'], Q['presidency']) == (9, 7) and (by[1]['won'], by[1]['n']) == (18, 19) and (by[700]['won'], by[700]['n']) == (8, 19)
    pub = {int(r['year']): float(r['forecast']) for r in csv.DictReader(open('data/issues/published.csv'))}
    assert {x['year']: x['forecast'] for x in Q['years'] if x['kind'] == 'published'} == pub == {2012: 51.3, 2016: 52.1, 2020: 48.6, 2024: 49.8}
    assert I.EVE == (10.844, 0.465, 0.315) and I.HUNDRED == (24.615, 0.307, 0.235), 'as printed in the paper of 2025'
    polls = I.gallup(); assert I.before(2024, 1, 'D', polls)[0] == 100 * 41 / 87 and I.before(2000, 1, 'D', polls)[0] is None and abs(I.before(1980, 1, 'D', polls)[0] - (50 + 100 * 32 / 67) / 2) < 1e-9
    import make_page                                                        # and the page carries the estimate and Graefe's own forecast, when there is one
    src = open(make_page.__file__).read(); assert "data['issues_2028'] = issues.build(" in src and "data['graefe_2028']" in src


if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(); print('ok', name)
