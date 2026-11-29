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
    /twelve months to October 2026/, /\(October 2025, never published, is left out\)/, /Read as an election year, the misery index would count against the Republicans, the party in power, and growth would favor them\./],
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
  ['2028 under way, no quarter out', vary(M => { M.next.so_far = {months: 2, quarters: 0, through: '2028-02', before: {inflation: 2.8, unemployment: 4.4, misery: 7.2, growth: 1.9}, now: {inflation: 3.1, unemployment: 4.6, misery: 7.7, growth: null}, misery_call: false}; }),
   [/So far in 2028, on figures through February 2028, consumer prices have averaged 3\.1% higher than in the same months of 2027 and unemployment has averaged 4\.6%: a misery index of 7\.7, against 7\.2 for all of 2027\./,
    /The first figure for real GDP per person in 2028, for its first quarter, comes out at the end of April\./, /On these figures, the misery index counts against the Republicans, the party in power\./], [/twelve months to/, /would (favor|count)/]],
  ['2028 under way, both against', vary(M => { M.next.so_far = {months: 8, quarters: 2, through: '2028-08', before: {inflation: 2.8, unemployment: 4.4, misery: 7.2, growth: 1.9}, now: {inflation: 3.4, unemployment: 4.9, misery: 8.3, growth: -0.4}, misery_call: false, growth_call: false, loss_rule: true}; }),
   [/Real GDP per person in the first two quarters is 0\.4% lower than in the same quarters of 2027, against growth of 1\.9% in 2027\./, /both rules count against the Republicans, the party in power, the lesson's “guaranteed loss”\./]],
  ['2028 under way, both for', vary(M => { M.next.so_far = {months: 9, quarters: 3, through: '2028-09', before: {inflation: 2.8, unemployment: 4.4, misery: 7.2, growth: 1.9}, now: {inflation: 2.1, unemployment: 4.1, misery: 6.2, growth: 2.6}, misery_call: true, growth_call: true, loss_rule: false}; }),
   [/consumer prices have averaged 2\.1% higher/, /first three quarters is 2\.6% higher/, /On these figures, both rules favor the Republicans, the party in power\./]],
  ['the result is in', vary(M => { M.next.done = true; }), [], [/Where 2028 stands/, /twelve months/]],
  ['the party in power not known', vary(M => { M.next.party = null; }), [/the misery index would count against the party in power, and growth would favor it\./], [/Republicans, the party/]],
  ['output shrinking now', vary(M => { M.next.trailing.now.growth = -0.6; M.next.trailing.calls = {misery: false, growth: false, positive: false, loss_rule: true}; }),
   [/Real GDP per person shrank 0\.6% over the four quarters/, /both rules would count against the Republicans, the party in power, the lesson's “guaranteed loss”\./]],
  ['nothing left out of the twelve months', vary(M => { M.next.trailing.skipped = []; }), [/over the twelve months before\. Real GDP/], [/never published/]],
];
let bad = 0;
for (const [name, M, must, no = []] of cases) {
  let T; try { T = miseryText(M); } catch (e) { bad++; console.error('FAIL ' + name + ': threw ' + e.message); continue; }
  const t = all(T);
  must.forEach(r => { if (!r.test(t)) { bad++; console.error('FAIL ' + name + ': missing ' + r + '\n  ' + t); } });
  no.forEach(r => { if (r.test(t)) { bad++; console.error('FAIL ' + name + ': should not say ' + r); } });
  if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL ' + name + ': ' + t); }
  if (name === 'the result is in' && (T.next != null || T.head != null)) { bad++; console.error('FAIL ' + name + ': the 2028 paragraph should be gone'); }
  if (process.argv.includes('-v')) console.log('[' + name + ']\n' + t + '\n');
}
// the live record: whatever it holds, nothing is left blank
const live = path.join(__dirname, '..', 'data', 'misery.json');
if (fs.existsSync(live)) { const t = all(miseryText(JSON.parse(fs.readFileSync(live, 'utf8')))); if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL the live record: ' + t); } }
if (bad) process.exit(1);
console.log('ok ("Can the misery index call the election?" on ' + cases.length + ' records, and the live one)');
