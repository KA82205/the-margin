"""The Senate seats reader (senate/wiki_2028.py) on made-up cells of Wikipedia's race summary: the candidates each seat lists. A
candidate with no page of their own has no link to read, and the reader must not take a name from somewhere else: the publisher a
citation links (an agency, a TV station), a template left standing, or a word of the citation. Nor may a placeholder or an
agency written where a name goes pass as a candidate. A cell whose status carries a lowercase {{party shading}} gives its words
without the cell's own |. The cases that always read well are checked to read the same.
    python tests/test_wiki_2028.py
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, os.path.join(ROOT, 'senate')); sys.path.insert(0, ROOT)
import wiki_2028 as W

R, D, L = '*{{Party stripe|Republican Party (US)}}', '*{{Party stripe|Democratic Party (US)}}', '*{{Party stripe|Libertarian Party (US)}}'
FEC = '<ref>{{cite web |title=Candidate overview |publisher=[[Federal Election Commission]]}}</ref>'
TV = '<ref>{{cite news |title=Poe jumps in |work=[[WHTM-TV|ABC27]]}}</ref>'
PLAIN = '<ref>{{cite web |url=https://example.org/a |title=Doe files}}</ref>'

# (what it is, the cell's bullets, the candidates read as (name, party))
CASES = [
    ('a linked candidate', [D + '[[Pat Moe]] (Democratic)'], [('Pat Moe', 'D')]),
    ('the label of a disambiguated link, a citation after', [R + '[[Kim Joe (politician)|Kim Joe]] (Republican)<ref name=x>{{cite news|work=[[The Hill]]}}</ref>'], [('Kim Joe', 'R')]),
    ('a link with its disambiguation shown', ['*[[Bob Foe (Republican politician)]]' + PLAIN], [('Bob Foe', 'R')]),
    ('bold, with a check mark and a result after the bracket', [D + "{{aye}} '''[[Ann Loe]]''' (Democratic) 72.0%"], [('Ann Loe', 'D')]),
    ('no page of their own, a result after the bracket', ['*{{Party stripe|Independent}}Tyler Roe (Independent) 1.8%'], [('Tyler Roe', 'I')]),
    ('no page, the citation links the FEC (Alabama)', [R + 'Jane Roe (Republican)' + FEC], [('Jane Roe', 'R')]),
    ('no page, the citation links a TV station (Pennsylvania)', [R + 'Sam Poe (Republican)' + TV], [('Sam Poe', 'R')]),
    ('no page, the citation has no link (Idaho)', [R + 'Lee Doe (Republican)' + PLAIN], [('Lee Doe', 'R')]),
    ('no page, a citation on its own lines', [R + 'Ivy Soe (Republican)<ref>{{cite web\n |title=Soe files\n |publisher=[[Federal Election Commission]]}}</ref>'], [('Ivy Soe', 'R')]),
    ('no page, a citation before the bracket', [D + 'Cy Hoe<ref>{{cite web|publisher=[[Politico]]}}</ref> (Democratic)'], [('Cy Hoe', 'D')]),
    ('no page, a named citation closed on itself', [R + 'Di Yoe (Republican)<ref name="fec" />'], [('Di Yoe', 'R')]),
    ('no page, a note in the line', [R + 'Fay Woe (Republican){{efn|Said so in a letter.}}'], [('Fay Woe', 'R')]),
    ('a comment in the line', [R + '<!-- added 12-20 -->Gil Voe (Republican)'], [('Gil Voe', 'R')]),
    ('a name with a link after it, not the link', [R + 'Al Zoe, mayor of [[Boise, Idaho|Boise]] (Republican)'], [('Al Zoe', 'R')]),
    ('a name with initials and a hyphen', [R + "J. D. Poe-O'Neil Jr. (Republican)"], [("J. D. Poe-O'Neil Jr.", 'R')]),
    ('the party from the stripe when no bracket gives one', [L + 'Flo Voe'], [('Flo Voe', 'L')]),
    ('the party from the bracket, not from the words of a citation', [R + 'Gus Uoe<ref>{{cite news|title=Democratic senator faces challenge}}</ref>'], [('Gus Uoe', 'R')]),
    ('a sort-name template', [D + '{{Sortname|Hal|Toe}} (Democratic)'], [('Hal Toe', 'D')]),
    ('two candidates, in the order listed', [D + '[[Pat Moe]] (Democratic)', R + 'Sam Poe (Republican)' + TV], [('Pat Moe', 'D'), ('Sam Poe', 'R')]),
    ('the placeholder', ['*TBD'], []),
    ('the placeholder, its citation linking an agency', ['*TBD<ref>{{cite web|publisher=[[Federal Election Commission]]}}</ref>'], []),
    ('an agency where a name goes', [R + '[[Federal Election Commission]] (Republican)'], []),
    ('an outlet where a name goes', ['*[[WHTM-TV|ABC27]] (Republican)'], []),
    ('words that are no name', ['*No declared candidates', '*Undeclared'], []),
]


def cell(bullets): return '{{Plainlist|\n' + '\n'.join(bullets) + '\n}}'


def row(state, status_cell, bullets, party='R'):
    full = {'R': 'Republican', 'D': 'Democratic'}[party]
    return (f'|-\n! [[2028 United States Senate election in {state}|{state}]]\n| {{{{Sortname|Pat|{state.split()[0]}son}}}}\n| {{{{Party shading/{full}}}}} | {full}\n'
            f'| data-sort-value=2022 | 2022\n| {{{{Party shading/{full}}}}} data-sort-value=1 | 1% X\n{status_cell}\n| nowrap | {cell(bullets)}\n')


def main():
    bad = []; check = lambda ok, msg: ok or bad.append(msg)
    for what, bullets, want in CASES:
        got = [(x['name'], x['party']) for x in W.declared(cell(bullets))]
        check(got == want, f'{what}: read {got}, not {want}')
        check(all(W.person(n) and not re.search(r'[{}\[\]|<>=\d]', n) for n, _ in got), f'{what}: a name with markup left in it: {got}')
    check(W.declared('') == [] and W.declared(None) == [], 'an empty cell has no candidates')
    one_line = W.declared('{{Plainlist|' + R + 'Ed Woe (Republican)}}')
    check(one_line == [{'name': 'Ed Woe', 'party': 'R'}], f'a list closed on its one line: {one_line}')

    # the reader's pieces
    check(all(W.person(n) for n in ('Pat Moe', 'Ana María Núñez', "Dan O'Brien", 'Mary-Ann Poe', 'Sy Loe III', 'Prince')), 'a real name was not accepted')
    check(not any(W.person(n) for n in ('', 'ABC27', 'Federal Election Commission', '{{Party stripe|Republican Party', 'WHTM-TV', 'TBD', '[[Pat Moe]]', 'Pat | Moe', 'x' * 61)),
          'something that is no name was accepted')

    # the table: the three states of the report, a seat whose status cell leads with a lowercase {{party shading}}, and an ordinary one
    status = lambda s: f'| data-sort-value=0 | {s}'
    table = ('==Race summary==\n=== Elections leading to the next Congress ===\n{| class="wikitable"\n! State\n'
             + row('Alabama', status("Incumbent's intent unknown"), [R + 'Jane Roe (Republican)' + FEC])
             + row('Idaho', status('Incumbent running.'), [R + 'Lee Doe (Republican)' + PLAIN])
             + row('Pennsylvania', status("Incumbent's intent unknown"), [R + 'Sam Poe (Republican)' + TV, D + '[[Pat Moe]] (Democratic)'], 'D')
             + row('New York', '| {{party shading/Democratic}} | Incumbent retiring', ['*TBD'], 'D')
             + row('Georgia', status('Incumbent running.'), ['*TBD'], 'D') + '|}\n')
    seats = {s['state']: s for s in W.seats('Intro.\n\n' + table)}
    check(set(seats) == {'AL', 'ID', 'PA', 'NY', 'GA'}, f'the seats read: {sorted(seats)}')
    pairs = lambda st: [(x['name'], x['party']) for x in seats[st]['declared']]
    check(pairs('AL') == [('Jane Roe', 'R')], f'Alabama: {pairs("AL")}')
    check(pairs('ID') == [('Lee Doe', 'R')], f'Idaho: {pairs("ID")}')
    check(pairs('PA') == [('Sam Poe', 'R'), ('Pat Moe', 'D')], f'Pennsylvania: {pairs("PA")}')
    check(pairs('NY') == [] and pairs('GA') == [], 'a seat with only TBD lists no one')
    check(seats['NY']['status'] == 'Incumbent retiring' and seats['NY']['running'] is False, f"New York: {seats['NY']['status']!r}, running {seats['NY']['running']}")
    check(seats['AL']['running'] is None and seats['ID']['running'] is True and seats['GA']['running'] is True, 'whether each senator runs is read as before')
    check(W.status_of('| Incumbent running.') == ('Incumbent running.', True), 'a status keeps its words and loses a leading |')
    print('FAIL: ' + '; '.join(bad) if bad else 'OK: the seats reader names each candidate by what the cell shows, and nothing else'); sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
