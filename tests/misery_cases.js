// The Research tab's "Can the misery index call the election?": every sentence is written from the record misery.py
// builds, so the wording is tried here on today's record (a copy kept in tests/misery_record.json, so the test does not
// move when FRED revises a figure) and on records made to differ from it: exceptions to the rules, other counts, the
// election year under way, the result in, the party in power unknown. Then on the live record, for anything left blank.
//     node tests/misery_cases.js [-v]
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'template.html'), 'utf8');
const a = src.indexOf('  function miseryText('), b = src.indexOf('\n  }\n', a) + 4;
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const miseryText = new Function('esc', src.slice(a, b) + '; return miseryText;')(esc);
const base = JSON.parse(fs.readFileSync(path.join(__dirname, 'misery_record.json'), 'utf8'));
const copy = o => JSON.parse(JSON.stringify(o));
const vary = f => { const M = copy(base); f(M); return M; };
const row = (M, y) => M.rows.find(r => r.year === y);
const all = T => Object.values(T).filter(v => v != null).join('\n');
const cases = [
  ['today', base, [/the misery index fell from 7\.7 to 6\.9, so the first rule pointed to Harris, who lost\./, /the misery index rule called 14 and the growth rule 15\./,
    /kept the White House in only 8 of them, so betting against it every time would have called 11\./, /right 13 times, missing 1956, 1976 and 1992\./, /They disagreed in 1952, 1968 and 2024, and the party in power lost all three\./,
    /exactly its counts, 13 for the misery index and 12 for growth, and the same five “guaranteed losses”\./, /Outside them the rules do worse\. In 1952, 1956, 2020 and 2024 the misery index rule called one of four, missing 1952, 1956 and 2024, and the growth rule three, missing 1956\./,
    /but not in 1956, an election the lesson does not test: the misery index rose from 4\.1 to 5\.6 and growth slowed from 5\.3% to 0\.3%, yet Eisenhower won 57\.8% of the two-party vote\./,
    /inflation fell from 4\.1% to 2\.9% while unemployment rose from 3\.6% to 4\.0%/, /prices in 2024 were still 21% higher than in 2020\./, /The growth rule pointed the other way, by a hair: real GDP per person grew 2\.0%, against 2\.1% in 2023\./,
    /growth was faster than in the same quarters of 2023 \(2\.1% against 1\.9%\), and the rule would have pointed to Harris too\./, /it called 11, no better than betting against the party in power every time\./,
    /January to September and the first three quarters/, /the growth rule's change in 2024, which leaves it at 14 of 19\./,
    /This estimate uses the survey of November 2026, with official figures through October 2026 for prices and unemployment and through the third quarter of 2026 for output\./,
    /is final once the official figures for all of 2028 are in, at the end of January 2029\./, /2027<br><small>estimate<\/small>/, /Republicans keep it, 74% chance/, /Republicans lose it, 55% chance/, /20% chance it happens/,
    /26 months before the end of the year, missed the change in the misery index by 1\.4 points in a typical year and the change in growth by 2\.4\./,
    /the leans held 80% of the time for the misery index, where they had said 75% on average, and 76% for growth, where they had said 76%\./, /\(0\.2 percent\)/,
    /<b>41% chance the Republicans keep the White House<\/b>/, /Put together, the two rules give the Republicans a 41% chance of keeping the White House\./,
    /With time for change added<br><small>added here; not in the lesson<\/small><\/td><td><\/td><td><\/td><td>53% chance the Republicans keep the White House/, /With approval added<br>.*13% chance/, /With both added<br>.*20% chance/,
    /Added here, as a note, are two things the lesson leaves out and the forecast’s own fundamentals read\./, /a party seeking a second term has kept the White House 7 times in 10, and one that has held it longer 1 time in 9; the Republicans are seeking a second term\./,
    /which stands at −31\.6 now and could move about 15 points either way by June 2028\./, /Laid on top of the rules’ 41%, as far as each has moved past elections, time for change raises the Republicans’ chance to 53% and approval lowers it to 13%; with both, it is 20%\./,
    /averaged 62% from the rules alone, 68% with time for change, 72% with approval and 78% with both, which favored the winner in 17 of 19\./, /None of this is part of the forecast\.(\n|$)/,
    /The party in power won 7 of the 9 elections where both rules favored it, none of the 3 where they disagreed and 1 of the 7 where both went against it\./,
    /pulled toward the overall one \(8 wins in 19\)/, /favored the winner in 16 of 19\./],
   [/Trump, who/, /held every time/]],
  ['the loss rule never broken', vary(M => { M.record.loss_rule.exceptions = []; M.record.loss_rule.lost = M.record.loss_rule.years.length; }),
   [/The “guaranteed loss” held every time it applied: in 1956, 1960, 1980, 2000, 2008, 2016 and 2020 growth slowed/], [/but not in/]],
  ['broken twice', vary(M => { M.record.loss_rule.exceptions = [1956, 1972]; M.record.loss_rule.lost = 5; }),
   [/held in five of the seven elections where growth slowed as the misery index rose, but not in 1956 and 1972\. In 1956, an election the lesson does not test, the misery index rose/, /In 1972 the misery index rose from 10\.3 to 8\.9/]],
  ['other counts in the lesson years', vary(M => { M.record.lesson.misery = 12; }), [/give 12 for the misery index and 12 for growth, against the lesson's own 13 and 12\./], [/exactly its counts/]],
  ['the party in power won one of the disagreements', vary(M => { M.record.disagree.power_won = 1; }), [/They disagreed in 1952, 1968 and 2024, and the party in power won one of them\./]],
  ['the party in power usually won', vary(M => { M.record.power_won = 12; }), [/kept the White House in 12 of them, so betting on it every time would have called 12\./, /worse than betting on the party in power every time/], [/only 12/]],
  ['the last election called right', vary(M => { const r = row(M, 2024); r.won = true; r.most_votes = true; }), [/pointed to Harris, who won\./], [/still 21% higher/]],
  ['no nominee names', vary(M => { const r = row(M, 2024); r.nominee = null; r.other = null; }), [/pointed to the Democrats, who lost\./, /would have pointed to the Democrats too\./]],
  ['both full-year calls kept before the vote', vary(M => { const r = row(M, 2024); r.pre.calls.growth = r.calls.growth; M.record.pre.changed.growth = []; }), [/every call stays the same\./], [/Counting only the first three quarters/]],
  ['2028 partly official', vary(M => { const N = M.next; N.years['2027'].months = 12; N.years['2027'].quarters = 4; N.years['2028'].months = 6; N.years['2028'].quarters = 2; N.through = {prices: '2028-06', output: '2028-04'}; N.survey = '2028Q2'; N.ahead = {misery: 6, growth: 6}; }),
   [/2027<br><small>official<\/small>/, /2028<br><small>partly official<\/small>/, /the survey of May 2028, with official figures through June 2028 for prices and unemployment and through the second quarter of 2028 for output\./, /Partly official: official figures for the months and quarters out, the forecasters’ for the rest\./,
    /6 months before the end of the year/], [/estimate<\/small>/]],
  ['the misery index final, growth still out', vary(M => { const N = M.next; N.final = {misery: true, growth: false}; N.ahead = {misery: 0, growth: 3}; N.years['2028'].months = 12; N.years['2028'].quarters = 3; }),
   [/Republicans keep it \(final\)/, /Republicans lose it, 55% chance/, /20% chance it happens/, /3 months before the end of the year, missed the change in growth by 2\.4 points in a typical year\./,
    /the leans held 76% of the time for growth, where they had said 76%\./], [/Republicans keep it, 74%/, /misery index by/, /0\.0 points/]],
  ['final', vary(M => { const N = M.next; N.status = 'final'; N.final = {misery: true, growth: true}; N.ahead = {misery: 0, growth: 0}; ['2027', '2028'].forEach(y => { N.years[y].months = 12; N.years[y].quarters = 4; }); N.lean.loss_rule = false;
      N.combos = {both: 0, misery_only: 1, growth_only: 0, neither: 0}; N.win.p = N.win.record.misery_only.rate; }),
   [/The official figures for 2028 are all in, so the rules can be read as for every election above\./, /2028<br><small>official<\/small>/, /Republicans keep it \(final\)/, /Republicans lose it \(final\)/, /It does not happen \(final\)/, /Official figures, as they stand today\./,
    /Real GDP is revised for years after the fact; the call follows the figures as they stand, as it does for every election above\./, /21% chance the Republicans keep the White House/, /None of this is part of the forecast\.(\n|$)/],
   [/it, \d+% chance/, /chance it happens/, /Leans/, /Survey of Professional/, /Put together/]],
  ['the loss rule leans to happen', vary(M => { M.next.lean.loss_rule = true; M.next.chance.loss_rule = 0.6; }), [/60% chance it happens/]],
  ['the forecasts not in yet', vary(M => { M.next = {year: 2028, party: 'R', status: 'waiting', done: false}; }),
   [/The rules compare 2028 with 2027\. The figures and forecasts they would be estimated from are not in yet\./], [/chance/, /Survey/]],
  ['the result is in', vary(M => { M.next.done = true; }), [], [/Where 2028 stands/, /chance/]],
  ['the party in power not known', vary(M => { M.next.party = null; }), [/The party in power keeps it, 74% chance/, /The party in power loses it, 55% chance/, /Both against it, the “guaranteed loss”/], [/Republicans/]],
  ['beside the forecast', vary(M => { M.forecast = {p_dem: 0.70595, p_rep: 0.289125}; }), [/17 of 19\. The Margin’s forecast, which reads the polls as well, gives the Republicans 29%\. None of this is part of the forecast\.(\n|$)/]],
  ['nothing added', vary(M => { delete M.next.added; M.forecast = {p_dem: 0.70595, p_rep: 0.289125}; }), [/16 of 19\. The Margin’s forecast, which reads the polls, approval and much more, gives the Republicans 29%\. None of this is part of the forecast\.(\n|$)/], [/Added here/, /added here/]],
  ['June approval in', vary(M => { M.next.added.approval = {now: -24.3, sd: 0, final: true}; }), [/which was −24\.3 in June 2028\./], [/could move/]],
  ['approval not available', vary(M => { delete M.next.added.variants.approval; delete M.next.added.variants.both; M.next.added.approval = null; }),
   [/time for change raises the Republicans’ chance to 53%\./, /averaged 62% from the rules alone and 68% with time for change\./], [/With approval added/, /Approval:/, /with both/]],
  ['a party seeking a third term', vary(M => { M.next.added.terms = 2; M.next.added.variants.time.p = 0.25; }), [/the Republicans have held it for 2 terms\./, /time for change lowers it to 25%/]],
  ['the Democrats in power', vary(M => { M.next.party = 'D'; M.next.win.party = 'D'; M.forecast = {p_dem: 0.62, p_rep: 0.37}; }), [/41% chance the Democrats keep the White House/, /gives the Democrats 63%\./], [/Republicans keep/]],
  ['final, the rules disagreeing', vary(M => { const N = M.next; N.status = 'final'; N.final = {misery: true, growth: true}; N.ahead = {misery: 0, growth: 0}; ['2027', '2028'].forEach(y => { N.years[y].months = 12; N.years[y].quarters = 4; });
      N.combos = {both: 0, misery_only: 1, growth_only: 0, neither: 0}; N.win.p = N.win.record.misery_only.rate; }),
   [/With the official figures in, the rules disagree\. The party in power won neither of the two elections like that; pulled toward the overall record \(8 wins in 19\), since it rests on few elections, that gives the Republicans a 21% chance of keeping the White House\./], [/Put together/]],
  ['no calibration yet', vary(M => { M.next.calibration = null; }), [/missed the change in the misery index by 1\.4 points in a typical year and the change in growth by 2\.4\.\n/], [/leans held/]],
];
let bad = 0;
for (const [name, M, must, no = []] of cases) {
  let T; try { T = miseryText(M); } catch (e) { bad++; console.error('FAIL ' + name + ': threw ' + e.message); continue; }
  const t = all(T);
  must.forEach(r => { if (!r.test(t)) { bad++; console.error('FAIL ' + name + ': missing ' + r + '\n  ' + t); } });
  no.forEach(r => { if (r.test(t)) { bad++; console.error('FAIL ' + name + ': should not say ' + r); } });
  if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL ' + name + ': ' + t); }
  if (name === 'the result is in' && (T.next != null || T.head != null || T.estTable != null)) { bad++; console.error('FAIL ' + name + ': the 2028 section should be gone'); }
  if (name === 'the forecasts not in yet' && T.estTable != null) { bad++; console.error('FAIL ' + name + ': no table without an estimate'); }
  if (process.argv.includes('-v')) console.log('[' + name + ']\n' + t + '\n');
}
// the live record: whatever it holds, nothing is left blank
const live = path.join(__dirname, '..', 'data', 'misery.json');
if (fs.existsSync(live)) { const t = all(miseryText(JSON.parse(fs.readFileSync(live, 'utf8')))); if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL the live record: ' + t); } }
if (bad) process.exit(1);
console.log('ok ("Can the misery index call the election?" on ' + cases.length + ' records, and the live one)');
