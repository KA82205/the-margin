// The Research tab's "Can the primaries and the economy call it together?": every sentence is written from the record
// misery.py builds, so the wording is tried here on today's record (a copy kept in tests/misery_record.json, so the test
// does not move when FRED revises a figure) and on records made to differ from it: other misses, the Primary Model's call
// in, the figures final or partly official, the forecasts not in yet, the result in, the party in power unknown. Then on
// the live record, for anything left blank.
//     node tests/misery_cases.js [-v]
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'template.html'), 'utf8');
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
if (src.includes('function miseryText(') || src.includes('id="s-misery"')) { console.error('FAIL: the misery index study is still on the page'); process.exit(1); }
const a2 = src.indexOf('  function togetherText('), b2 = src.indexOf('\n  }\n', a2) + 4;
const togetherText = new Function('esc', src.slice(a2, b2) + '; return togetherText;')(esc);
const base = JSON.parse(fs.readFileSync(path.join(__dirname, 'misery_record.json'), 'utf8'));
const copy = o => JSON.parse(JSON.stringify(o));
const vary = f => { const M = copy(base); f(M); return M; };
const row = (M, y) => M.rows.find(r => r.year === y);
let bad = 0;
// "Can the primaries and the economy call it together?" (togetherText), on the same record and records made to differ.
// The number row and the 2028 table come as rows of [label, text]; each is read here as "label: text", one to a line.
const allT = T => Object.values(T).filter(v => v != null).map(v => Array.isArray(v) ? v.map(r => r.join(': ')).join('\n') : v).join('\n');
const tg = (M, y) => M.together.rows.find(x => x.year === y);
const tcases = [
  ['together today', base, [/Helmut Norpoth’s Primary Model reads the primaries\. William Bosshardt’s two rules, from a lesson he wrote for high-school economics classes, read the economy: the misery index, inflation plus unemployment, must not rise in the election year/, /it is not Norpoth’s or Bosshardt’s own\./,
    /The rules are from William Bosshardt, <a href="https:\/\/econedlink\.org\/resources\/economic-misery-and-presidential-elections\/" rel="noopener">“Economic Misery and Presidential Elections”<\/a> \(EconEdLink, Council for Economic Education\)\./,
    /from the Bureau of Labor Statistics, and growth is in real GDP per person, from the Bureau of Economic Analysis, all read through FRED\.$/m,
    /This estimate uses the survey of November 2026, with official figures through October 2026 for prices and unemployment and through the third quarter of 2026 for output\./,
    /is final once the official figures for all of 2028 are in, at the end of January 2029\./, /2027<br><small>estimate<\/small>/, /Favors the Republicans, 74% chance/, /Goes against the Republicans, 55% chance/,
    /<small>3\.2% \+ 4\.2%<\/small>/, /26 months before the end of the year, missed the change in the misery index by 1\.4 points in a typical year and the change in growth by 2\.4\./, /\(0\.2 percent\)/,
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
  ['together: no split elections', vary(M => { M.together.record.split = []; }), [/as Norpoth reports it; from 1996 they are the forecasts he published\. The rules are from/], [/national vote/]],
  ['together: 2028 partly official', vary(M => { const N = M.next; N.years['2027'].months = 12; N.years['2027'].quarters = 4; N.years['2028'].months = 6; N.years['2028'].quarters = 2; N.through = {prices: '2028-06', output: '2028-04'}; N.survey = '2028Q2'; N.ahead = {misery: 6, growth: 6}; }),
   [/2027<br><small>official<\/small>/, /2028<br><small>partly official<\/small>/, /the survey of May 2028, with official figures through June 2028 for prices and unemployment and through the second quarter of 2028 for output\./, /Partly official: official figures for the months and quarters out, the forecasters’ for the rest\./,
    /6 months before the end of the year/], [/estimate<\/small>/]],
  ['together: the misery index final, growth still out', vary(M => { const N = M.next; N.final = {misery: true, growth: false}; N.ahead = {misery: 0, growth: 3}; N.years['2028'].months = 12; N.years['2028'].quarters = 3; }),
   [/Favors the Republicans \(final\)/, /Goes against the Republicans, 55% chance/, /3 months before the end of the year, missed the change in growth by 2\.4 points in a typical year\./], [/Republicans, 74%/, /misery index by/]],
  ['together: the economy final', vary(M => { const N = M.next; N.status = 'final'; N.final = {misery: true, growth: true}; N.ahead = {misery: 0, growth: 0}; ['2027', '2028'].forEach(y => { N.years[y].months = 12; N.years[y].quarters = 4; });
      Object.assign(M.together.next, {rules: 0, status: 'final'}); }),
   [/The official figures for 2028 are all in, so the rules read as they do for every election above\./, /2028<br><small>official<\/small>/, /Favors the Republicans \(final\)/, /Goes against the Republicans \(final\)/, /Official figures, as they stand today\./,
    /^The two rules: Final: at least one goes against the Republicans\.$/m], [/chance/, /Survey of Professional/, /missed the change/]],
  ['together: the forecasts not in yet', vary(M => { M.next = {year: 2028, party: 'R', status: 'waiting', done: false}; Object.assign(M.together.next, {rules: null, lean: null, status: 'waiting'}); }),
   [/^The two rules: Not estimated yet\.$/m], [/Survey/, /<table|<thead/, /estimate<\/small>/]],
  ['together: the party in power not known', vary(M => { M.together.next.party = null; M.next.party = null; }), [/^None of this is part of the forecast\.$/m], [/Where 2028/, /Survey/, /<thead/]],
];
for (const [name, M, must, no = []] of tcases) {
  let T; try { T = togetherText(M); } catch (e) { bad++; console.error('FAIL ' + name + ': threw ' + e.message); continue; }
  const t = allT(T);
  must.forEach(r => { if (!r.test(t)) { bad++; console.error('FAIL ' + name + ': missing ' + r + '\n  ' + t); } });
  no.forEach(r => { if (r.test(t)) { bad++; console.error('FAIL ' + name + ': should not say ' + r); } });
  if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL ' + name + ': ' + t); }
  if (name === 'together: the result in' && (T.est != null || T.estTable != null || T.now != null)) { bad++; console.error('FAIL ' + name + ': the 2028 section should be gone'); }
  if ((T.est == null) !== (T.estTable == null) || (T.est == null) !== (T.estCap == null)) { bad++; console.error('FAIL ' + name + ': the 2028 figures come whole or not at all'); }
  if (process.argv.includes('-v')) console.log('[' + name + ']\n' + t + '\n');
}
// the live record: whatever it holds, nothing is left blank
const live = path.join(__dirname, '..', 'data', 'misery.json');
if (fs.existsSync(live)) { const L = JSON.parse(fs.readFileSync(live, 'utf8')), t = L.together ? allT(togetherText(L)) : ''; if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL the live record: ' + t); } }
if (bad) process.exit(1);
console.log('ok ("Can the primaries and the economy call it together?" on ' + tcases.length + ' records and the live one; the misery index study is off the page)');
