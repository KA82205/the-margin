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
const a2 = src.indexOf('  function togetherText('), b2 = src.indexOf('\n  }\n', a2) + 4;
const togetherText = new Function('esc', src.slice(a2, b2) + '; return togetherText;')(esc);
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
    /is final once the official figures for all of 2028 are in, at the end of January 2029\./, /2027<br><small>estimate<\/small>/, /Republicans keep it, 74% chance/, /Republicans lose it, 55% chance/,
    /26 months before the end of the year, missed the change in the misery index by 1\.4 points in a typical year and the change in growth by 2\.4\./,
    /the leans held 80% of the time for the misery index, where they had said 75% on average, and 76% for growth, where they had said 76%\./, /\(0\.2 percent\)/,
    /For 2028, the rules are run below as a model, with time for change and approval added\./,
    /<td><b>The model<\/b><br><small>the two rules, with time for change and approval added<\/small><\/td><td><\/td><td><\/td><td><b>20% chance the Republicans keep the White House<\/b><\/td>/,
    /The model’s chance comes from William Bosshardt’s two rules, with time for change and approval added\./,
    /since 1952 it won 7 of the 9 elections where both rules favored it, none of the 3 where they disagreed and 1 of the 7 where both went against it, each record pulled toward the overall one \(8 wins in 19\)/,
    /a party seeking a second term has kept the White House 7 times in 10, and one that has held it longer 1 time in 9; the Republicans are seeking a second term\./,
    /which stands at −31\.6 now and could move about 15 points either way by June 2028\./,
    /For 2028 it gives the Republicans a 20% chance of keeping the White House, allowing for how far the estimates and approval can still move\./,
    /the model gave the eventual winner a 78% chance on average and favored the winner in 17 of 19, missing 1960, which it called even, and 1976\./, /None of this is part of the forecast\.(\n|$)/],
   [/Trump, who/, /held every time/, /Put together/, /[Aa]dded here/, /With both added/, /rules alone/, /chance it happens/]],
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
   [/Republicans keep it \(final\)/, /Republicans lose it, 55% chance/, /allowing for how far the estimates and approval can still move/, /3 months before the end of the year, missed the change in growth by 2\.4 points in a typical year\./,
    /the leans held 76% of the time for growth, where they had said 76%\./], [/Republicans keep it, 74%/, /misery index by/, /0\.0 points/]],
  ['final', vary(M => { const N = M.next; N.status = 'final'; N.final = {misery: true, growth: true}; N.ahead = {misery: 0, growth: 0}; ['2027', '2028'].forEach(y => { N.years[y].months = 12; N.years[y].quarters = 4; }); N.lean.loss_rule = false;
      N.combos = {both: 0, misery_only: 1, growth_only: 0, neither: 0}; N.model.p = 0.087; N.model.approval = {now: -27.4, sd: 0, final: true}; }),
   [/The official figures for 2028 are all in, so the rules can be read as for every election above\./, /2028<br><small>official<\/small>/, /Republicans keep it \(final\)/, /Republicans lose it \(final\)/, /Official figures, as they stand today\./,
    /Real GDP is revised for years after the fact; the call follows the figures as they stand, as it does for every election above\./, /<b>9% chance the Republicans keep the White House<\/b>/,
    /which was −27\.4 in June 2028\. For 2028 it gives the Republicans a 9% chance of keeping the White House\. Tested/, /None of this is part of the forecast\.(\n|$)/],
   [/it, \d+% chance/, /chance it happens/, /Leans/, /Survey of Professional/, /could move/, /allowing for/]],
  ['the forecasts not in yet', vary(M => { M.next = {year: 2028, party: 'R', status: 'waiting', done: false}; }),
   [/The rules compare 2028 with 2027\. The figures and forecasts they would be estimated from are not in yet\./], [/chance/, /Survey/]],
  ['the result is in', vary(M => { M.next.done = true; }), [], [/Where 2028 stands/, /chance/]],
  ['the party in power not known', vary(M => { M.next.party = null; M.next.model = null; }), [/The party in power keeps it, 74% chance/, /The party in power loses it, 55% chance/], [/Republicans/, /The model/, /model,/]],
  ['beside the forecast', vary(M => { M.forecast = {p_dem: 0.70595, p_rep: 0.289125}; }),
   [/missing 1960, which it called even, and 1976\.(\n|$)/, /(^|\n)The Margin’s forecast, which reads the polls as well, gives the Republicans 29%\. None of this is part of the forecast\.(\n|$)/], [/rules alone/]],
  ['no model', vary(M => { M.next.model = null; M.forecast = {p_dem: 0.70595, p_rep: 0.289125}; }),
   [/where they had said 76%\. None of this is part of the forecast\.(\n|$)/], [/The model/, /model,/, /Margin’s forecast/, /White House<\/b>/]],
  ['June approval in', vary(M => { M.next.model.approval = {now: -24.3, sd: 0, final: true}; }),
   [/which was −24\.3 in June 2028\. For 2028 it gives the Republicans a 20% chance of keeping the White House, allowing for how far the estimates can still move\./], [/could move about/, /estimates and approval/]],
  ['a party seeking a third term', vary(M => { M.next.model.terms = 2; M.next.model.p = 0.12; }),
   [/the Republicans have held it for 2 terms\./, /<b>12% chance the Republicans keep the White House<\/b>/, /gives the Republicans a 12% chance/], [/seeking a second term\./]],
  ['the Democrats in power', vary(M => { M.next.party = 'D'; M.next.model.party = 'D'; M.forecast = {p_dem: 0.62, p_rep: 0.37}; }),
   [/20% chance the Democrats keep the White House/, /the Democrats are seeking a second term\./, /gives the Democrats a 20% chance/, /gives the Democrats 63%\./], [/Republicans keep/, /the Republicans/]],
  ['one miss, called even', vary(M => { M.next.model.test.missed = [{year: 1960, p: 0.502}]; M.next.model.test.right = 18; }), [/favored the winner in 18 of 19, missing 1960, which it called even\./], [/even,/]],
  ['three misses, the even one in the middle', vary(M => { M.next.model.test.missed = [{year: 1952, p: 0.61}, {year: 1960, p: 0.502}, {year: 1976, p: 0.696}]; M.next.model.test.right = 16; }),
   [/missing 1952, 1960, which it called even, and 1976\./]],
  ['three misses, the even one first', vary(M => { M.next.model.test.missed = [{year: 1960, p: 0.498}, {year: 1976, p: 0.696}, {year: 1992, p: 0.55}]; M.next.model.test.right = 16; }),
   [/missing 1960, which it called even, 1976 and 1992\./], [/,,/]],
  ['no misses', vary(M => { M.next.model.test.missed = []; M.next.model.test.right = 19; }), [/favored the winner in 19 of 19\./], [/19 of 19,/]],
  ['no calibration yet', vary(M => { M.next.calibration = null; }), [/missed the change in the misery index by 1\.4 points in a typical year and the change in growth by 2\.4\.\n/, /missing 1960, which it called even, and 1976\. None of this is part of the forecast\.(\n|$)/], [/leans held/]],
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
// "Can the primaries and the economy call it together?" (togetherText), on the same record and records made to differ.
// The number row and the 2028 table come as rows of [label, text]; each is read here as "label: text", one to a line.
const allT = T => Object.values(T).filter(v => v != null).map(v => Array.isArray(v) ? v.map(r => r.join(': ')).join('\n') : v).join('\n');
const tg = (M, y) => M.together.rows.find(x => x.year === y);
const tcases = [
  ['together today', base, [/Helmut Norpoth’s Primary Model reads the primaries\. William Bosshardt’s two rules read the economy/, /it is not Norpoth’s or Bosshardt’s own\./,
    /^18 of 19: elections called since 1952$/m, /^8 of 8: since 1996, when Norpoth began publishing his forecasts$/m, /^1956: the one miss$/m,
    /^1952 to 2024\. Each square is in the color of the party it favored; an open one is a call that missed\.$/m, /in 2000 and 2016 the winner lost the national vote\./,
    /^The one miss was 1956, when Eisenhower won although the rules went against the Republicans\.$/m,
    /With only the figures published by Election Day the record is 17 of 19: in 2024 growth read 2\.1% against 1\.9% the year before, so both rules favored Harris\./,
    /^Where 2028 stands$/m, /^The Republicans hold the White House, so they need both\.$/m,
    /^Primary Model: No call until the 2028 primaries; added here when Norpoth publishes his forecast\.$/m,
    /^The two rules: 38% chance both end up favoring the Republicans\. The misery index leans their way; growth leans against them\.$/m,
    /^The call: No call yet\. For now the economy side leans against the Republicans\.$/m, /^None of this is part of the forecast\.$/m], [/alone/, /15 of 19/, /16 of 19/, /^17 of 19: /m]],
  ['together: the Primary Model in for the party in power', vary(M => { M.together.next.pm = true; }),
   [/^Primary Model: Favors the Republicans\.$/m, /^The call: No call yet\. For now the economy side leans against the Republicans\.$/m], [/No call until/]],
  ['together: the Primary Model in against it', vary(M => { M.together.next.pm = false; M.together.next.rules = 0.7; M.together.next.lean = {misery: true, growth: true}; }),
   [/^Primary Model: Favors the Democrats\.$/m, /^The two rules: 70% chance both end up favoring the Republicans\. The misery index leans their way; growth leans their way\.$/m, /^The call: Goes to the Democrats\.$/m], [/No call yet/]],
  ['together: the figures final, both rules for it, the model too', vary(M => { Object.assign(M.together.next, {pm: true, rules: 1, status: 'final'}); }),
   [/^The two rules: Final: both favor the Republicans\.$/m, /^The call: Goes to the Republicans\.$/m], [/leans/, /chance both/]],
  ['together: the figures final, a rule against it, no model yet', vary(M => { Object.assign(M.together.next, {pm: null, rules: 0, status: 'final'}); }),
   [/^The two rules: Final: at least one goes against the Republicans\.$/m, /^The call: Goes to the Democrats, whatever the Primary Model says\.$/m]],
  ['together: the figures final for it, no model yet', vary(M => { Object.assign(M.together.next, {pm: null, rules: 1, status: 'final'}); }), [/^The call: Waits on the Primary Model\.$/m]],
  ['together: no estimate yet', vary(M => { Object.assign(M.together.next, {rules: null, lean: null, status: 'waiting'}); }), [/^The two rules: Not estimated yet\.$/m, /^The call: No call yet\.$/m], [/leans/]],
  ['together: the Democrats in power', vary(M => { M.together.next.party = 'D'; }), [/^The Democrats hold the White House, so they need both\.$/m, /38% chance both end up favoring the Democrats/], [/Republicans hold/]],
  ['together: the result in', vary(M => { M.together.next.done = true; }), [/^None of this is part of the forecast\.$/m], [/Where 2028/, /hold the White House/, /^Primary Model:/m]],
  ['together: two misses', vary(M => { const x = tg(M, 1976); x.call = true; M.together.record.call = 17; M.together.record.missed.call = [1956, 1976]; }),
   [/^It missed 1956 and 1976: in 1956 Eisenhower won although the rules went against the Republicans and in 1976 both favored Ford, who lost\.$/m, /^1956 and 1976: the misses$/m]],
  ['together: no misses', vary(M => { Object.assign(M.together.record, {call: 19, pre_call: 19}); M.together.record.missed.call = []; M.together.record.missed.pre_call = []; }),
   [/^It has not missed\.$/m, /With only the figures published by Election Day, every call is the same\./, /^19 of 19: elections called since 1952$/m, /^None: missed$/m], [/one miss/]],
  ['together: the same by Election Day', vary(M => { M.together.record.missed.pre_call = [1956]; M.together.record.pre_call = 18; }), [/every call is the same\./, /^18 of 19: elections called since 1952$/m], [/17 of 19/]],
  ['together: no split elections', vary(M => { M.together.record.split = []; }), [/as Norpoth reports it; from 1996 they are the forecasts he published\.$/m], [/national vote/]],
];
for (const [name, M, must, no = []] of tcases) {
  let T; try { T = togetherText(M); } catch (e) { bad++; console.error('FAIL ' + name + ': threw ' + e.message); continue; }
  const t = allT(T);
  must.forEach(r => { if (!r.test(t)) { bad++; console.error('FAIL ' + name + ': missing ' + r + '\n  ' + t); } });
  no.forEach(r => { if (r.test(t)) { bad++; console.error('FAIL ' + name + ': should not say ' + r); } });
  if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL ' + name + ': ' + t); }
  if (process.argv.includes('-v')) console.log('[' + name + ']\n' + t + '\n');
}
// the live record: whatever it holds, nothing is left blank
const live = path.join(__dirname, '..', 'data', 'misery.json');
if (fs.existsSync(live)) { const L = JSON.parse(fs.readFileSync(live, 'utf8')), t = all(miseryText(L)) + (L.together ? '\n' + allT(togetherText(L)) : ''); if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL the live record: ' + t); } }
if (bad) process.exit(1);
console.log('ok ("Can the misery index call the election?" on ' + cases.length + ' records, "Can the primaries and the economy call it together?" on ' + tcases.length + ', and the live one)');
