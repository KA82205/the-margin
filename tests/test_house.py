"""The House forecast's readers and checks (house/): each district's row and candidates as the overview writes them, a
runoff and an all-party first round, the states' map changes, the overview's seat count, what a member has said about
running and the chance it leaves the others, a redraw whose leans are not yet updated, a redrawing state's leans given
as TBD and a member moved into a district they now share, the back-test's list of races, and the checks that stop a run.
    python tests/test_house.py
"""
import json, os, re, sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(ROOT, 'house'))
import wiki_house as WH, live as LV, after_election as AE

PAGE = """{{Infobox election
| party1 = Democratic Party (United States)
| seats1 = '''259–262'''{{efn|name=x|Two runoffs.}}
| party2 = Republican Party (United States)
| seats2 = 173
}}
=== Summary district map changes ===
{|class="wikitable sortable"
!rowspan=2 |State
!rowspan=2 |Status
!rowspan=2 class="unsortable" |Notes
!colspan=3 |Change in partisanship
|-
![[#Alabama|Alabama]]
|data-sort-value=0 {{ya|text=New districts enacted}}
|A note.
|{{steady}}
|-
![[#Maryland|Maryland]]
|data-sort-value=3 {{pending|Pending legislative action}}
|A note.
|colspan=3 {{TBA}}
|-
![[#Missouri|Missouri]]
|data-sort-value=3 {{no2|[[2026 Missouri Proposition A|Districts left in place]]}}
|A note.
|{{Same}}
|}

==Alabama==
{| class="wikitable"
|-
!{{ushr|AL|1|X}}
|{{shading PVI|R|17}}
|{{sortname|Barry|Moore}}
|style="background-color:#FFB6B6" |Republican
|[[2020 United States House of Representatives elections in Alabama|2020]]
|{{Party shading/Republican/Hold}} |Incumbent retired to run for U.S. Senate.<br/>Republican hold.
|{{plainlist}}
*{{Party stripe|Republican Party (US)}}{{Aye}} '''[[Jerry Carl]]''' (Republican) 58.9%
*{{Party stripe|Democratic Party (US)}}Clyde Jones Jr. (Democratic) 41.0%
{{endplainlist}}
|-
!{{ushr|AL|2|X}}
|{{shading PVI|R|7}}
|{{sortname|Shomari|Figures}}
|style="color:black;background-color:#B0CEFF" |Democratic
|[[2024 United States House of Representatives elections in Alabama|2024]]
|Incumbent re-elected.
|{{plainlist}}
*{{Party stripe|Democratic Party (US)}}{{Aye}} '''[[Shomari Figures]]''' (Democratic) 53.7%
*{{Party stripe|Republican Party (US)}}[[Rhett Marques]] (Republican/Cons.) 46.1%
{{endplainlist}}
|}
"""
LA = """{{plainlist}}
{{collapsible list|title={{small|General election:}}
{{Party stripe|Democratic Party (US)}}{{mby}} Chauna Banks (Democratic) 19.4%
{{Party stripe|Republican Party (US)}}{{mby}} [[Blake Miguez]] (Republican) 19.2%
{{Party stripe|Republican Party (US)}}[[Rick Edmonds]] (Republican) 18.8%
{{Party stripe|Democratic Party (US)}}Rubia Garcia (Democratic) 12.8%}}
*{{small|'''Runoff:'''}}
*{{Party stripe|Democratic Party (US)}}{{aye}} '''Chauna Banks''' (Democratic)
*{{Party stripe|Republican Party (US)}}[[Blake Miguez]] (Republican)
{{endplainlist}}"""
GA = """
==Georgia==
{| class="wikitable"
|-
!rowspan=2 |{{ushr|GA|6|X}}
|rowspan=2 |TBD
|{{sortname|Lucy|McBath}}
|style="color:black;background-color:#B0CEFF" |Democratic
|[[2018 United States House of Representatives elections in Georgia|2018]]
|Incumbent's intent unknown
|rowspan=2 |TBD
|-
|{{sortname|Rich|McCormick}}<br/>{{small|Redistricted from the {{ushr|GA|7|C}}}}
|style="background-color:#FFB6B6" |Republican
|[[2022 United States House of Representatives elections in Georgia|2022]]
|Incumbent's intent unknown
|-
!{{ushr|GA|7|X}}
|TBD
|{{sortname|Brian|Jack}}
|style="background-color:#FFB6B6" |Republican
|[[2024 United States House of Representatives elections in Georgia|2024]]
|Incumbent's intent unknown
|TBD
|-
!{{ushr|GA|8|X}}
|{{Shading PVI|R|15}}
|{{sortname|Austin|Scott}}
|style="background-color:#FFB6B6" |Republican
|[[2010 United States House of Representatives elections in Georgia|2010]]
|Incumbent's intent unknown
|TBD
|-
!{{ushr|GA|9|X}}
|{{sortname|Andrew|Clyde}}
|style="background-color:#FFB6B6" |Republican
|[[2020 United States House of Representatives elections in Georgia|2020]]
|Incumbent's intent unknown
|TBD
|}
"""
BOX = """==District 4==
{{Election box begin no change | title = Republican primary results }}
{{Election box winning candidate with party link no change | candidate = Jeanine Driscoll | party = Republican Party (United States) | votes = 13,063 | percentage = 90.8 }}
{{Election box end}}
===General election===
{{Election box begin|title=2026 New York's 4th congressional district election}}
{{Election box winning candidate with party link |party = Democratic Party (United States) |candidate = [[Laura Gillen]] (incumbent) |votes = 160,000 |percentage = 55.0 }}
{{Election box candidate with party link |party = Republican Party (United States) |candidate = ''Jeanine Driscoll'' |votes = 120,000 |percentage = 41.2 }}
{{Election box candidate with party link |party = Conservative Party of New York State |candidate = ''Jeanine Driscoll'' |votes = 11,000 |percentage = 3.8 }}
{{Election box total no change |votes = 291,000 |percentage = 100 }}
{{Election box end}}
==District 5==
"""


def main():
    bad = []; check = lambda ok, msg: ok or bad.append(msg)
    R = WH.rows(PAGE, 2026)
    check([(r['state'], r['district'], r['pvi']) for r in R] == [('AL', 1, -17.0), ('AL', 2, -7.0)], f'the districts and their leans: {[(r["state"], r["district"], r["pvi"]) for r in R]}')
    check([r['first_elected'] for r in R] == [[2020], [2024]], f'the year each member was first elected: {[r["first_elected"] for r in R]}')
    two = WH.rows(PAGE.replace('[[2020 United States House of Representatives elections in Alabama|2020]]', '2016<br />2018 (lost renomination)<br />2022', 1), 2026)[0]
    check(two['first_elected'] == [2022] and two['status'] == R[0]['status'], f'a second stint: {two["first_elected"]}, "{two["status"]}"')
    c = WH.candidates(R[0]['candidates_raw'])
    check([(x['name'], x['party'], x['share'], x['won']) for x in c] == [('Jerry Carl', 'R', 58.9, True), ('Clyde Jones Jr.', 'D', 41.0, False)], f'candidates and shares: {c}')
    c2 = WH.candidates(R[1]['candidates_raw'])
    check(c2[1]['party'] == 'R', f'a fusion line ("Republican/Cons.") is the Republican: {c2}')
    la = WH.candidates(LA)
    gen = [x for x in la if x['round'] == 'general']; run = [x for x in la if x['round'] == 'runoff']
    check(len(gen) == 4 and sum(x['share'] for x in gen if x['party'] == 'D') == 32.2 and gen[0]['runoff'] and len(run) == 2 and run[0]['won'] and not run[1]['won'],
          f'an all-party first round and its runoff: {la}')
    check(WH.candidates('TBD') == [], 'a seat still to be decided gives no candidates')
    check(WH.map_changes(PAGE) == {'AL': 'enacted', 'MD': 'pending', 'MO': 'in place'}, f'map changes: {WH.map_changes(PAGE)}')
    check(AE.seats_box(PAGE) == {'D': (259, 262), 'R': 173}, f'the overview\'s seats, a range while undecided: {AE.seats_box(PAGE)}')
    g, r = WH.general_box(BOX.split('==District 5==')[0])
    dv = sum(x['votes'] for x in g['candidates'] if x['party'] == 'D'); rv = sum(x['votes'] for x in g['candidates'] if x['party'] == 'R')
    check(r is None and dv == 160000 and rv == 131000 and len(g['candidates']) == 2, f'the general box, a candidate on two lines once: {g}')
    secs = WH.district_sections('intro\n' + BOX, 'NY')
    check(sorted(secs) == [4, 5], f'district sections: {sorted(secs)}')
    # what members have said
    cases = {"Incumbent's intent unknown": 'unknown', 'Incumbent’s intent unknown': 'unknown', '2020 2024 (lost renomination) 2026 Incumbent\'s intent unknown': 'unknown',
             'Incumbent retiring to run for Senate': 'out', 'Incumbent running for re-election.': 'running', 'Incumbent running for Governor of Ohio.': 'out',
             'Incumbent renominated.': 'renominated', 'Incumbent lost renomination.': 'out', 'Incumbent resigned.': 'out', 'Incumbent died.': 'out', '': 'unknown'}
    for s, want in cases.items():
        check(LV.plan(s) == want, f'"{s}" reads as {LV.plan(s)}, not {want}')
    # the chance a member who has not said runs: the past rate less those who have said they are running
    LV.YEAR = 2028
    model = {'members': {'run_share': 0.87, 'primary_loss': 0.02}, 'redraw_sd': 0.8, 'redraw_move_sd': 9.7}
    text = PAGE.replace('Incumbent retired to run for U.S. Senate.<br/>Republican hold.', "Incumbent's intent unknown").replace('Incumbent re-elected.', 'Incumbent running for re-election.')
    text = re.sub(r'\{\{plainlist\}\}.*?\{\{endplainlist\}\}', 'TBD', text, flags=re.S)                 # before the primaries: no nominees
    W, ch, pu, nu = LV.districts(text, model, None)
    check(nu == 1 and abs(pu - min(0.97, max(0.5, (0.87 * 2 - 0.98) / 1))) < 1e-9 and W.p_inc_d[1] == 0.98 and W.p_inc_r[1] == 0 and W.p_inc_r[0] == pu,
          f'members\' chances of running: {pu}, {W[["p_inc_d", "p_inc_r"]].values.tolist()}')
    # by years in office: two members who have not said share the chance left by the odds of their years in office
    s = LV.spread(np.array([0.95, 0.86, 0.86]), 2.6)
    check(abs(s.sum() - 2.6) < 1e-6 and s[0] > s[1] == s[2], f'chances moved together to a total: {s}')
    rcm = {'members': dict(model['members'], run_chance={'adopted': True, 'years': 5, 'below': 0.95, 'from': 0.86}), 'redraw_sd': 0.8, 'redraw_move_sd': 9.7}
    both = text.replace('Incumbent running for re-election.', "Incumbent's intent unknown")
    W5, _, pu5, nu5 = LV.districts(both, rcm, None)
    check(nu5 == 2 and abs(W5.p_inc_r[0] + W5.p_inc_d[1] - 0.87 * 2) < 1e-6 and W5.p_inc_d[1] > W5.p_inc_r[0] and list(W5.member_years) == [[8], [4]],
          f'by years in office: Moore (8 years) {W5.p_inc_r[0]:.3f}, Figures (4 years) {W5.p_inc_d[1]:.3f}')
    W6, _, _, _ = LV.districts(both, {'members': dict(rcm['members'], run_chance=dict(rcm['members']['run_chance'], adopted=False)), 'redraw_sd': 0.8, 'redraw_move_sd': 9.7}, None)
    check(abs(W6.p_inc_r[0] - W6.p_inc_d[1]) < 1e-9, 'a split that did not do better is not used: one chance for both')
    # the polls tab's list: every general-election matchup on the pages read, counted or not and why
    import polls as PO
    TABLE = ('{| class="wikitable"\n! Poll source\n! Date(s) administered\n! Sample size\n! Jane Doe (D)\n! John Roe (R)\n'
             '|-\n| Acme Polling\n| November 1–3, 2027\n| 600 (LV)\n| 48%\n| 44%\n'
             '|-\n| DCCC (D)\n| October 1–3, 2027\n| 400 (LV)\n| 50%\n| 40%\n|}\n')
    after, before = pd.Timestamp('2027-12-01'), pd.Timestamp('2027-11-02')
    L0 = PO.listing([TABLE], {'state': 'AL', 'district': 1}, 2028, None, None, after)
    check([(p['pollster'], p['counted'], p['why']) for p in L0] == [('Acme Polling', False, 'The nominees are not chosen yet'), ('DCCC', False, 'Paid for by a party or a campaign')]
          and L0[0]['cands'] == [{'name': 'Jane Doe', 'party': 'D', 'pct': 48.0}, {'name': 'John Roe', 'party': 'R', 'pct': 44.0}] and L0[0]['district'] == 1 and L0[0]['n'] == 600, f'listed before the nominees: {L0}')
    Pn = pd.DataFrame(PO.parse(TABLE, 'Jane Doe', 'John Roe', 'AL', 1, 2028))
    L1 = PO.listing([TABLE, TABLE], {'state': 'AL', 'district': 1}, 2028, ('Jane Doe', 'John Roe'), Pn, after)
    check([(p['pollster'], p['counted']) for p in L1] == [('Acme Polling', True), ('DCCC', False)], f'the nominees\' poll counts, once, and the party\'s does not: {[(p["pollster"], p["counted"], p["why"]) for p in L1]}')
    check(PO.listing([TABLE], {'state': 'AL', 'district': 1}, 2028, ('Jane Doe', 'Bob Smith'), Pn, after)[0]['why'] == 'Not the nominees\' matchup', 'another matchup is listed, not counted')
    check(PO.listing([TABLE], {'state': 'AL', 'district': 1}, 2028, ('Jane Doe', 'John Roe'), Pn, before)[0]['why'] == 'Not finished yet', 'a poll still in the field is not counted')
    # the members' file: one row a seat one member held, whether they were on the November ballot from the training rows
    Rm = pd.DataFrame({'state': ['AL', 'AL', 'AL'], 'district': [1, 2, 3], 'members': [[('Barry Moore', 'R')], [('Shomari Figures', 'D')], [('A B', 'R'), ('C D', 'R')]],
                       'first_elected': [[2020], [2024], [2010, 2012]]})
    X = AE.member_rows(2026, Rm, pd.DataFrame({'state': ['AL'] * 3, 'district': [1, 2, 3], 'inc_d': [0, 1, 0], 'inc_r': [0, 0, 1]}))
    check(list(X.member) == ['Barry Moore', 'Shomari Figures'] and list(X.years) == [6, 2] and list(X.ran) == [0, 1], f'the members\' file: {X.to_dict("records")}')
    # Alabama enacted a new map; while its leans equal the last election's, the redraw's spread is added
    latest = pd.DataFrame({'state': ['AL', 'AL'], 'district': [1, 2], 'pvi': [-17.0, -7.0]})
    W2, _, _, _ = LV.districts(text, model, latest)
    check((W2.extra_sd == model['redraw_move_sd']).all(), f'a new map with the old leans: {W2.extra_sd.tolist()}')
    W3, _, _, _ = LV.districts(text, model, latest.assign(pvi=[-18.0, -7.0]))
    check((W3.extra_sd == 0).all(), f'a new map with new leans: {W3.extra_sd.tolist()}')
    # once the nominees are named, they decide who is on the ballot: Figures is the Democrats' nominee, so he runs;
    # in the 1st, Moore is not the Republicans' nominee (Carl is), so the seat is open
    W4, _, _, _ = LV.districts(PAGE, model, None)
    check(list(W4.plan) == ['lost', 'renominated'] and W4.p_inc_r[0] == 0 and W4.p_inc_d[1] == 1, f'nominees decide: {W4[["plan", "p_inc_d", "p_inc_r"]].values.tolist()}')
    check(LV.same_person('Shomari Figures', 'Shomari Figures') and not LV.same_person('Barry Moore', 'Jerry Carl'), 'the same person, and not')
    # the polls of a district, read with the Senate's table reader: a sponsored poll and a party committee's left out
    import polls as PO
    POLLS = """==District 9==
===General election===
====Polling====
{| class="wikitable"
! Poll source
! Date(s)<br />administered
! Sample<br />size
! Margin<br />of error
! Marcy<br />Kaptur (D)
! Derek<br />Merrin (R)
|-
|RedBox Research (D)
|October 20-23, 2026
|858 (LV)
|±4.5%
|'''49%'''
|43%
|-
|DCCC Analytics Department
|September 22–23, 2026
|481 (LV)
|±4.5%
|48%
|48%
|-
|Siena College
|October 1–5, 2026
|600 (LV)
|±4.0%
|47%
|46%
|-
|Remington Research{{efn|Poll sponsored by the NRCC}}
|October 3–6, 2026
|500 (LV)
|±4.4%
|44%
|48%
|}
"""
    got = PO.parse(POLLS, 'Marcy Kaptur', 'Derek Merrin', 'OH', 9, 2026)
    check([(p['pollster'], p['partisan']) for p in got] == [('RedBox Research', 'D'), ('DCCC Analytics Department', 'P'), ('Siena College', ''), ('Remington Research', 'P')], f'district polls: {got}')
    A = PO.averages(pd.DataFrame(got), 2026)
    last = A[A.days == 14]
    check(len(last) == 1 and abs(last.poll.iloc[0] - 100 * 47 / 93) < 1e-3 and last.polls.iloc[0] == 1, f'only the poll that is not partisan counts: {A.to_dict("records")}')

    # a state redrawing: leans given as TBD until the new lines' are out, and a member moved into a district they now
    # share, whose "Redistricted from" note opens the row's second line: that member, not a district of its own
    G = WH.rows(GA, 2028)
    check([(r['district'], r['pvi'], r['pvi_tbd']) for r in G] == [(6, None, True), (7, None, True), (8, -15.0, False), (9, None, False)],
          f'the redrawn state\'s districts and leans: {[(r["district"], r["pvi"], r["pvi_tbd"]) for r in G]}')
    check(G[0]['members'] == [('Lucy McBath', 'D'), ('Rich McCormick', 'R')] and G[0]['first_elected'] == [2018, 2022],
          f'two members in one district: {G[0]["members"]}, {G[0]["first_elected"]}')
    check(G[1]['members'] == [('Brian Jack', 'R')] and WH.candidates(G[1]['candidates_raw']) == [], f'a TBD lean is not read as a candidate: {G[1]}')
    # a TBD lean is the earlier lines', with the redraw's spread; a lean missing for no reason the page gives stays
    # missing, so the checks still count it
    WG, _, _, _ = LV.districts(GA, model, pd.DataFrame({'state': ['GA'] * 3, 'district': [6, 7, 8], 'pvi': [25.0, -11.0, -15.0]}))
    g = WG.set_index('district')
    check(g.pvi[6] == 25.0 and g.pvi[7] == -11.0 and g.pvi[8] == -15.0 and pd.isna(g.pvi[9]) and int(WG.pvi.isna().sum()) == 1, f'TBD leans: {g.pvi.tolist()}')
    check(g.extra_sd[6] == g.extra_sd[7] == model['redraw_move_sd'] and g.extra_sd[8] == 0 and 'earlier lines' in g.lean_note[6], f'their spread: {g.extra_sd.tolist()}')
    # a state going back to an earlier year's lines (data/house/lines.json): a TBD lean is the district's lean in that year
    WE, _, _, _ = LV.districts(GA, model, pd.DataFrame({'state': ['GA'] * 3, 'district': [6, 7, 8], 'pvi': [25.0, -11.0, -15.0]}), {'GA': {'year': 2022, 'pvi': {6: -11.0, 7: 10.0, 8: -16.0}}})
    e = WE.set_index('district')
    check(e.pvi[6] == -11.0 and e.pvi[7] == 10.0 and e.pvi[8] == -15.0 and e.extra_sd[6] == model['redraw_move_sd'] and e.lean_note[7].endswith('in 2022'),
          f'the earlier year\'s lines: {e.pvi.tolist()}, {e.lean_note.tolist()}')

    # the back-test's list of races adds up to its totals, year by year
    B = json.load(open(os.path.join(ROOT, 'data', 'house', 'backtest.json'))); C = pd.read_csv(os.path.join(ROOT, 'data', 'house', 'backtest_districts.csv'))
    for t in (x for x in B['rows'] if x['days'] == 1):
        q = C[C.year == t['year']]
        check((len(q), int(((q.p > 0.5) == (q.winner == 'D')).sum())) == (t['races'], t['called']), f'{t["year"]}: {len(q)} races listed, {t["races"]} in the totals')

    # the checks that stop a run
    try:
        LV.validate(W, {'blend': 52.0}, 230.0); bad.append('two districts passed the checks')
    except RuntimeError as e:
        check('2 districts' in str(e), f'the checks: {e}')
    print('\n'.join(bad) if bad else 'all House checks pass'); return not bad


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
