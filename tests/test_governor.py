"""The governor forecast's readers and checks (governor/): the overview's table of races in its older and newer forms,
the year each governor was first elected (a second stint too), what a governor has said about running, the chance of
running by years in office, the nominees once named, the governors of the states with no race, the same person told
apart, and the checks that stop a run.
    python tests/test_governor.py
"""
import os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(ROOT, 'governor'))
import wiki_governor as WG, gov_live as GL, gov_fit as GF

OLD = """== Race summary ==
{| class="wikitable sortable"
|- valign=bottom
! State
! Incumbent
! Party
! First<br />elected
! Result
! Candidates
|-
! [[#Alabama|Alabama]]
| {{sortname|Bob|Riley}}
| {{party shading/Republican}} | Republican
| [[2002 Alabama gubernatorial election|2002]]
| Incumbent [[2006 Alabama gubernatorial election|re-elected]].
| nowrap | {{plainlist|
* {{party stripe|Republican Party (US)}}{{aye}} '''{{sortname|Bob|Riley}}''' (Republican) 57.5%
* {{party stripe|Democratic Party (US)}}[[Lucy Baxley]] (Democratic) 41.6%
}}
|-
! [[#Alaska|Alaska]]
| {{sortname|Frank|Murkowski}}
| {{party shading/Republican}} | Republican
| [[2002 Alaska gubernatorial election|2002]]
| {{party shading/Republican/Hold}} | Incumbent lost renomination.<br />New governor [[2006 Alaska gubernatorial election|elected]].<br />'''Republican hold'''.
| nowrap | {{plainlist|
* {{party stripe|Republican Party (US)}}{{aye}} '''{{sortname|Sarah|Palin}}''' (Republican) 48.3%
* {{party stripe|Democratic Party (US)}}[[Tony Knowles (politician)|Tony Knowles]] (Democratic) 41.0%
}}
|}
"""
NEW = """== Race summary ==
=== States ===
{| class="wikitable sortable"
|- valign=bottom
! State
! Governor
! Party
! First<br />elected
! Last race
! Status
! Candidates
|-
! [[#Delaware|Delaware]]
| {{sortname|Matt|Meyer}}
| {{party shading/Text/Democratic}}
| [[2024 Delaware gubernatorial election|2024]]
| {{party shading/Democratic}} data-sort-value=-56.1 | 56.1% D
| Incumbent’s intent unknown
| TBD
|-
! [[#Montana|Montana]]
| {{sortname|Greg|Gianforte}}
| {{party shading/Text/Republican}}
| [[2020 Montana gubernatorial election|2020]]
| {{party shading/Republican}} data-sort-value=58.9 | 58.9% R
| {{party shading/Hold}} | Incumbent term-limited
| TBD
|-
! [[#Indiana|Indiana]]
| {{sortname|Mike|Braun}}
| {{party shading/Text/Republican}}
| [[2024 Indiana gubernatorial election|2024]]
| {{party shading/Republican}} data-sort-value=54.4 | 54.4% R
| Incumbent running
|{{plainlist|
*{{Party stripe|Republican Party (US)}}[[Mike Braun]] (Republican)
*{{Party stripe|Democratic Party (US)}}Jane Roe (Democratic)
}}
|}
"""


def main():
    bad = []; check = lambda ok, msg: ok or bad.append(msg)
    a = WG.races(OLD, 2006)
    check([(r['state'], r['governor'], r['party']) for r in a] == [('AL', 'Bob Riley', 'R'), ('AK', 'Frank Murkowski', 'R')], f'the older table: {a}')
    check(a[0]['candidates'][0]['won'] and a[0]['candidates'][0]['share'] == 57.5 and 'lost renomination' in a[1]['status'], f'winners and statuses: {a}')
    b = WG.races(NEW, 2028)
    check([(r['state'], r['governor'], r['party'], r['last_race']) for r in b] == [('DE', 'Matt Meyer', 'D', '56.1% D'), ('MT', 'Greg Gianforte', 'R', '58.9% R'), ('IN', 'Mike Braun', 'R', '54.4% R')], f'the newer table: {b}')
    check([GL.plan(r['status']) for r in b] == ['unknown', 'term', 'running'], f'what governors said: {[r["status"] for r in b]}')
    check(WG.nominees(b[0]) is None and WG.nominees(b[2]) == ('Jane Roe', 'Mike Braun'), f'nominees: {WG.nominees(b[2])}')
    for s, want in {'Incumbent retiring': 'out', 'Incumbent running for U.S. Senate': 'out', 'Incumbent lost renomination': 'out', 'Incumbent renominated': 'nominee', '': 'unknown'}.items():
        check(GL.plan(s) == want, f'"{s}" reads as {GL.plan(s)}, not {want}')
    # the year first elected, a governor back for a second stint included, without it spilling into the status
    check([r['first_elected'] for r in a] == [2002, 2002] and [r['first_elected'] for r in b] == [2024, 2020, 2024], f'first elected: {[r["first_elected"] for r in a + b]}')
    two = OLD.replace('[[2002 Alabama gubernatorial election|2002]]', '[[1974 California gubernatorial election|1974]]<br />[[1978 California gubernatorial election|1982]] (retired)<br />[[2010 Alabama gubernatorial election|2010]]', 1)
    c2 = WG.races(two, 2006)[0]
    check(c2['first_elected'] == 2010 and c2['status'].startswith('Incumbent'), f'a second stint: {c2["first_elected"]}, "{c2["status"]}"')
    # the chance of running by years in office: the split fitted, then used for a governor who has not said
    T = pd.DataFrame([{'year': 2006 + 2 * (i // 4), 'governor': f'G{i}', 'status': '', 'first_elected': 2006 + 2 * (i // 4) - (i % 3) * 2, 'inc_d': int(i % 10 != 3), 'inc_r': 0} for i in range(40)] +
                     [{'year': 2006 + 2 * (i // 2), 'governor': f'L{i}', 'status': '', 'first_elected': 2006 + 2 * (i // 2) - 8 - (i % 3) * 2, 'inc_d': int(i % 5 == 0), 'inc_r': 0} for i in range(20)] +
                     [{'year': 2010, 'governor': 'X', 'status': 'Incumbent term-limited', 'first_elected': 2002, 'inc_d': 0, 'inc_r': 0}])
    rc = GF.run_chance(T)
    check(rc and 5 <= rc['years'] <= 8 and rc['below'] == 0.9 and rc['from'] == 0.2 and rc['n_below'] + rc['n_from'] == 60 and rc['adopted'], f'the split: {rc}')
    M = {'governors_ran': 0.76, 'run_chance': {'adopted': True, 'years': 8, 'below': 0.84, 'from': 0.28}}
    check([GL.chance_of_running(M, y) for y in (4, 7, 8, 12, None)] == [0.84, 0.84, 0.28, 0.28, 0.76], 'the chance of running by years in office')
    check(GL.chance_of_running({'governors_ran': 0.76, 'run_chance': dict(M['run_chance'], adopted=False)}, 12) == 0.76, 'a split that did not do better is not used')
    R = GL.race_rows({2028: b}, {}, M, pd.Timestamp('2026-11-28'), lambda y, s: 5.0)
    check(list(R.p_runs) == [0.84, 0.0, 1.0] and list(R.years_in_office) == [4, 8, 4], f'each race: {list(R.p_runs)}, {list(R.years_in_office)}')
    check(WG.same_person('Mike Braun', 'Michael Braun') and WG.same_person('Kay Ivey', 'Kay E. Ivey') and not WG.same_person('Mike Braun', 'Mike Pence'), 'the same person, and not')
    # the states with no race: the winner of their last election
    pages = {WG.overview(2026): {'text': OLD.replace('2006', '2026')}, WG.overview(2028): {'text': NEW}}
    hold, up = GL.holdovers(pages, {2028: b})
    check(hold == {'AL': 'R', 'AK': 'R'} and up == {'DE', 'MT', 'IN'}, f'holdovers: {hold}, {up}')
    # Louisiana's own calendar: October 9 and November 20 in 2027 (the Secretary of State's calendar; six weeks before the runoff is a
    # week earlier when the runoff would fall on the weekend after Thanksgiving), and November's election day for everybody else
    D = pd.Timestamp; day = lambda y, st: tuple(str(d.date()) if d is not None else None for d in GL.race_days(y, st))
    check([day(2027, 'LA'), day(2031, 'LA'), day(2027, 'KY'), day(2028, 'LA'), day(2028, 'NC')] ==
          [('2027-10-09', '2027-11-20'), ('2031-10-11', '2031-11-22'), ('2027-11-02', None), ('2028-11-07', None), ('2028-11-07', None)], 'the days the states vote')
    three = lambda la: NEW.split('|-')[0] + ''.join(f'''|-
! [[2027 {n} gubernatorial election|{n}]]
| {{{{Shading PVI|R|10}}}}
| {{{{sortname|Some|{n}}}}}
| {{{{party shading/Republican}}}} | Republican
| [[2023 {n} gubernatorial election|2023]]
| Incumbent running
| {{{{Plainlist|
{c}
}}}}
''' for n, c in (('Kentucky', '* {{party stripe|Democratic Party (US)}}{{Aye}} \'\'\'[[Ann Blue]]\'\'\' (Democratic) 51.0%\n* {{party stripe|Republican Party (US)}}[[Al Red]] (Republican) 48.0%'), ('Louisiana', la))) + '|}'
    first = '* {{party stripe|Republican Party (US)}}%s [[Jeff Red]] (Republican) %s%%\n* {{party stripe|Democratic Party (US)}}%s [[Bea Blue]] (Democratic) 30.0%%\n* {{party stripe|Republican Party (US)}}%s [[Cal Red]] (Republican) 21.0%%'
    says = lambda la, today: (lambda R: {r['state']: (GL.pending(r, 2027, D(today)), (GL.next_day(2027, r['state'], D(today)) - D(today)).days) for r in R})(WG.races(three(la), 2027))
    before, won = first % ('', '49.0', '', ''), first % ('{{Aye}}', '56.0', '', '')
    to_two = '{{small|First round:}}\n' + first % ('{{mby}}', '49.0', '{{mby}}', '') + "\n* {{small|'''Runoff:'''}}\n* {{party stripe|Republican Party (US)}}[[Jeff Red]] (Republican)\n* {{party stripe|Democratic Party (US)}}[[Bea Blue]] (Democratic)"
    same = '{{small|First round:}}\n' + first % ('{{mby}}', '41.0', '', '{{mby}}') + "\n* {{small|'''Runoff:'''}}\n* {{party stripe|Republican Party (US)}}[[Jeff Red]] (Republican)\n* {{party stripe|Republican Party (US)}}[[Cal Red]] (Republican)"
    check(says(before, '2027-10-08') == {'KY': (True, 25), 'LA': (True, 1)} and says(before, '2027-10-09')['LA'] == (True, 0), f'up to the first round: {says(before, "2027-10-08")}')
    check(says(before, '2027-10-10')['LA'] == (True, 41) and says(to_two, '2027-11-05') == {'KY': (False, -3), 'LA': (True, 15)}, f'then to the runoff: {says(to_two, "2027-11-05")}')
    check(not says(won, '2027-10-10')['LA'][0] and not says(same, '2027-10-20')['LA'][0] and not says(to_two, '2027-11-21')['LA'][0], 'and out of the forecast once somebody has won, or only one party is left')
    check(WG.nominees(WG.races(three(to_two), 2027)[1]) == ('Bea Blue', 'Jeff Red') and WG.nominees(WG.races(three(before), 2027)[1]) is None, 'the runoff\'s two are its nominees')
    seat = lambda la, races: GL.holdovers({WG.overview(2027): {'text': three(la)}, WG.overview(2023): {'text': three(before).replace('2027', '2023')}}, races)
    check(seat(won, {})[0] == {'KY': 'D', 'LA': 'R'} and seat(same, {})[0]['LA'] == 'R' and seat(to_two, {2027: [{'state': 'LA'}]}) == ({'KY': 'D'}, {'LA'}), f'who holds the seat then: {seat(won, {})}')
    # the checks that stop a run
    try:
        GL.validate(pd.DataFrame({'state': ['DE'], 'lean': [8.0]}), hold, up, {'blend': 52.0}); bad.append('five states passed the checks')
    except RuntimeError as e:
        check('states accounted for' in str(e), f'the checks: {e}')
    print('\n'.join(bad) if bad else 'all governor checks pass'); return not bad


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
