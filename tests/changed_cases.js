// The presidential page's "What changed" on very different days: every kind of input moving, each direction, the lead
// changing hands, gaps between days, and the switches the calendar brings. The words must come from the record alone.
//     node tests/changed_cases.js [-v]
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'template.html'), 'utf8');
const a = src.indexOf('  function changedText('), b = src.indexOf('\n  }\n', a) + 4;
const longDate = s => new Date(s + 'T12:00:00').toLocaleDateString('en-US', {month: 'long', day: 'numeric', year: 'numeric'});
const ST = {PA: {name: 'Pennsylvania'}, MI: {name: 'Michigan'}};
const changedText = new Function('longDate', 'ST', src.slice(a, b) + '; return changedText;')(longDate, ST);

const base = {date: '2026-11-29', since: '2026-11-28', shown: [70, 71], chance: [70.16, 70.95], national: [52.05, 52.12], ev_median: [301, 302], other: 0, method: -0.00002,
  parts: [{key: 'approval', name: 'Presidential approval', d: 0.00319}, {key: 'models', name: "Tipping Point's models", d: 0.0048}],
  reasons: {approval: {net: [-31.2, -31.6], added: [], renewed: [], aged: [{pollster: 'The Honest Poll', end: '2026-10-29', approve: 37, disapprove: 62}], left: [], revised: [],
                       window: ['2026-10-30', '2026-11-29'], window_days: 30, pooled: [false, false], official_wait: [null, null]},
            models: {enns: [52.14, 52.235], desart: [49.846, 49.846], combined: [50.982, 51.029], sources: {enns: 'site run', desart: 'site run'}}, days: [710, 709]}};
const day = (o, r) => Object.assign({}, base, o, {reasons: Object.assign({}, base.reasons, r || {})});
const A = o => Object.assign({}, base.reasons.approval, {aged: []}, o);
const poll = (who, end, ap, dis) => ({pollster: who, end, approve: ap, disapprove: dis});
const enns = {models: {enns: [52.14, 52.4], desart: [49.846, 49.846], sources: {enns: 'site run', desart: 'site run'}}};
const cases = [
  ['November 29: an old poll ages out', base, [/^On November 29, 2026, Democrats’ chance of winning rose from 70% to 71% \(70\.16% to 70\.95% before rounding\)\./,
    /What moved it: the president’s net approval falling from −31\.2 to −31\.6, which moved both models the forecast averages: its own approval equation \(\+0\.3 points\) and Tipping Point’s \(\+0\.5 points\)\./,
    /No new approval poll came in, but The Honest Poll’s survey \(37% approve, 62% disapprove, conducted to October 29\) aged out of the 30-day average\./,
    /Tipping Point’s approval-and-economy model went from D\+4\.3 to D\+4\.5, on the same approval average\./, /There were no new polls of the race itself\./, /D\+4\.1 to D\+4\.2\.$/],
    [/long-range model went/, /method/, /which the forecast averages in/]],
  ['approval climbs on a new poll', day({shown: [71, 69], chance: [70.9, 69.2], parts: [{key: 'approval', d: -0.012}, {key: 'models', d: -0.006}]},
    {approval: A({net: [-31.6, -29.8], added: [poll('YouGov', '2026-12-01', 38, 58)]}), models: {enns: [52.235, 51.8], desart: [49.846, 49.846]}}),
    [/fell from 71% to 69%/, /the president’s net approval rising from −31\.6 to −29\.8, which moved both models the forecast averages: its own approval equation \(−1\.2 points\) and Tipping Point’s \(−0\.6 points\)\./,
     /One new approval poll came in: YouGov’s survey \(38% approve, 58% disapprove, conducted to December 1\)\./], [/aged out/, /no new approval poll/, /moving toward the Republicans/]],
  ['a pollster replaces its poll, another is revised', day({}, {approval: A({renewed: [poll('Ipsos', '2026-11-30', 31, 66)], revised: [{pollster: 'Verasight', end: '2026-11-13', approve: [31, 32], disapprove: [66, 65]}]})}),
    [/Ipsos published a newer poll, which replaced its older one\./, /Verasight’s figures were revised\./], [/no new approval poll/]],
  ['four polls age out', day({}, {approval: A({aged: [poll('A', '2026-10-29', 40, 55), poll('B', '2026-10-29', 41, 54), poll('C', '2026-10-29', 39, 57), poll('D', '2026-10-29', 38, 58)]})}),
    [/A’s survey .*, B’s survey .*, C’s survey .* and one more aged out of the 30-day average\./]],
  ['new economic figures', day({parts: [{key: 'models', d: 0.009}]}, {approval: undefined, economy: {through: ['2026-09', '2026-10'], revised: false, weight: [0.55, 0.55]}, ...enns}),
    [/Tipping Point’s approval-and-economy model went from D\+4\.3 to D\+4\.8, on state economic figures through October 2026\./], [/approval average/, /net approval/, /new weight/]],
  ['economic figures revised, the weight changed', day({parts: [{key: 'models', d: 0.004}]}, {approval: undefined, economy: {through: ['2026-10', '2026-10'], revised: true, weight: [0.55, 0.6]}, ...enns}),
    [/on revised state economic figures and a new weight for the economy \(0\.55 to 0\.6\)\./]],
  ['new state approval figures', day({parts: [{key: 'models', d: 0.006}]}, {approval: undefined, state_approval: {source: ['Civiqs', 'Civiqs'], as_of: ['2026-11-26', '2026-12-30']}, ...enns}),
    [/on new state approval figures from Civiqs, as of December 30\./]],
  ['Tipping Point changes how a model is calculated', day({parts: [{key: 'models', d: 0.003}]}, {approval: undefined, ...enns}),
    [/went from D\+4\.3 to D\+4\.8, though nothing it reads changed, so the change is in how it is calculated\./]],
  ['the site changes its method', day({shown: [70, 72], chance: [70.2, 71.8], parts: [], method: 0.016}, {approval: undefined, models: undefined, method: ['The size of each state\'s error is now measured on the last five elections. Tested forward, it scored better.']}),
    [/What moved it: a change to the method \(\+1\.6 points\)\./, /The method changed\. The size of each state's error is now measured on the last five elections\./], [/Tested forward/]],
  ['new national polls', day({parts: [{key: 'polls', d: 0.008}, {key: 'models', d: 0.002}]}, {approval: undefined,
     national_polls: {added: [{pollster: 'Emerson', end: '2026-12-02', d: 'Gavin Newsom', r: 'JD Vance', share: 51}, {pollster: 'Echelon', end: '2026-12-01', d: 'Gavin Newsom', r: 'JD Vance', share: 50.5}],
                      aged: [{pollster: 'Old Poll', end: '2026-06-01', d: 'X', r: 'Y', share: 47}], left: [], window_days: 180, n: [28, 29], average: [50.14, 50.6]},
     models: {enns: [52.235, 52.235], desart: [49.846, 50.2], sources: {}}}),
    [/What moved it: the national polls \(\+0\.8 points\) and Tipping Point’s models/, /Two new national polls came in: Emerson \(Gavin Newsom v JD Vance, conducted to December 2\) and Echelon/,
     /One national poll aged out of the 180-day window\./, /Their average went from D\+0\.3 to D\+1\.2\./, /Tipping Point’s long-range model went from R\+0\.3 to D\+0\.4, on the national polls\./], [/no new polls of the race/]],
  ['new state polls', day({parts: [{key: 'state_polls', d: 0.002}]}, {approval: undefined, models: undefined, state_polls: {added: [{place: 'PA', pollster: 'Quinnipiac', end: '2026-12-03'}, {place: 'MI', pollster: 'EPIC', end: '2026-12-02'}], left: [], n: [1, 3]}}),
    [/the state polls \(\+0\.2 points\)/, /Two new state polls came in, in Pennsylvania and Michigan\./], [/no new polls of the race/]],
  ['the lead changes hands', day({shown: [52, 48], chance: [51.7, 48.3], parts: [{key: 'approval', d: -0.034}]}, {approval: A({net: [-10, -4], added: [poll('Gallup', '2028-02-01', 45, 49)]}), models: undefined}),
    [/the lead changed hands: Republicans’ chance of winning rose from 48% to 52%/, /net approval rising from −10\.0 to −4\.0 \(\+3\.4 points\)/]],
  ['Republicans ahead and gaining', day({shown: [40, 38], chance: [40.1, 37.9], parts: [{key: 'approval', d: -0.022}]}, {approval: A({net: [-5, -2], added: [poll('Gallup', '2028-02-01', 47, 49)]}), models: undefined}),
    [/Republicans’ chance of winning rose from 60% to 62%/, /\(\+2\.2 points\)/], [/lead changed/]],
  ['three days since the last run', day({since: '2026-11-26', shown: [70, 72], chance: [70.3, 71.6], parts: [{key: 'time', d: 0.0006}, {key: 'models', d: 0.012}]}, {days: [712, 709]}),
    [/rose from 70% on November 26 to 72%/, /three days fewer until the election \(\+0\.1 points\)/]],
  ['a new poll on the issues', day({shown: [55, 54], chance: [55.2, 53.9], parts: [{key: 'issues', d: -0.012}]}, {approval: undefined, models: undefined,
     issues: {trust: [59, 55], dem: [54, 52], added: [{pollster: 'Strength In Numbers/Verasight', end: '2028-10-16', dem: 44, rep: 41}], aged: [{pollster: 'Gallup', end: '2028-07-17', dem: 47, rep: 40}]}}),
    [/What moved it: which party people trust on the issues, moving toward the Republicans \(−1\.2 points\)\./, /One new poll on the issues came in: Strength In Numbers\/Verasight \(Democrats 44%, Republicans 41%, conducted to October 16\)\. One poll on the issues aged out of the 90-day average\./]],
  ['time alone', day({shown: [74, 75], chance: [74.4, 74.6], parts: [{key: 'time', d: 0.002}]}, {approval: undefined, models: undefined}),
    [/What moved it: one day fewer until the election \(\+0\.2 points\)\./, /As the election gets closer, the forecast’s uncertainty narrows and the polls count for more\./, /There were no new polls of the race itself\./]],
  ['no split recorded', day({parts: null}), [/What moved it was not recorded that day\.$/], [/There were no new polls/]],
  ['the official window opens', day({}, {approval: A({pooled: [false, true], window: ['2028-06-01', '2028-06-20'], window_days: 19})}),
    [/The approval average moved to the official window, which began June 1: every poll in it counts, by its size alone\./]],
  ['the official window waits for pollsters', day({}, {approval: A({official_wait: [null, {pollsters: 4, needed: 10}]})}),
    [/The official approval window has opened, but the average keeps its trailing window until 10 pollsters have polled in it \(4 so far\)\./]],
  ['June is complete', day({parts: [{key: 'time', d: 0.02}]}, {approval: undefined, models: undefined, june_approval: [null, -12.3]}),
    [/June is complete, so from today the forecast’s approval equation uses June’s net approval \(−12\.3\)\./]],
  ['the authors publish', day({parts: [{key: 'models', d: 0.01}]}, {approval: undefined, authors: {fixed: [false, true], sources: [{enns: 'site run', desart: 'site run'}, {enns: 'authors\' published forecast', desart: 'site run'}]},
     models: {enns: [52.2, 53.0], desart: [49.8, 49.8], sources: {enns: 'authors\' published forecast', desart: 'site run'}}}),
    [/The authors’ published approval-and-economy forecast went from D\+4\.4 to D\+6\.0, on the authors’ own published forecast, which replaced Tipping Point’s run of their model\./]],
  ['the vice president\'s adjustment', day({parts: [{key: 'models', d: 0.003}]}, {approval: undefined, vp: {name: 'JD Vance', gap: [2.3, 3.1], applied: [false, false]}, ...enns}),
    [/on a change in the adjustment for the vice president, JD Vance\./]],
  ['tickets and candidates', day({parts: [{key: 'models', d: 0.003}]}, {approval: undefined, candidates: {people: [['A'], ['B']], tickets_changed: true}, models: {enns: [52.2, 52.2], desart: [49.8, 50.4]}}),
    [/long-range model went from R\+0\.4 to D\+0\.8, on a change in the candidates polled\./, /The parties’ tickets changed\./]],
  ['approval and the economy both feed the models: kept apart', day({parts: [{key: 'models', d: 0.009}, {key: 'approval', d: 0.003}]}, {economy: {through: ['2026-09', '2026-10'], revised: false, weight: [0.55, 0.55]}, ...enns}),
    [/What moved it: Tipping Point’s models, which the forecast averages in, moving toward the Democrats \(\+0\.9 points\) and the president’s net approval falling from −31\.2 to −31\.6 \(\+0\.3 points\)\./,
     /on the same approval average and state economic figures through October 2026\./], [/which moved both models/]],
  ['the two move opposite ways: kept apart', day({parts: [{key: 'approval', d: 0.004}, {key: 'models', d: -0.002}]}),
    [/the president’s net approval falling from −31\.2 to −31\.6 \(\+0\.4 points\) and Tipping Point’s models, which the forecast averages in, moving toward the Republicans \(−0\.2 points\)\./], [/which moved both models/]],
  ['approval through both models, and a day less', day({shown: [70, 72], chance: [70.3, 71.6], parts: [{key: 'approval', d: 0.008}, {key: 'models', d: 0.005}, {key: 'time', d: 0.001}]}),
    [/What moved it: the president’s net approval falling from −31\.2 to −31\.6, which moved both models the forecast averages: its own approval equation \(\+0\.8 points\) and Tipping Point’s \(\+0\.5 points\); and one day fewer until the election \(\+0\.1 points\)\./]],
  ['the long-range model moves too: kept apart', day({parts: [{key: 'approval', d: 0.004}, {key: 'models', d: 0.003}]}, {models: {enns: [52.14, 52.235], desart: [49.846, 50.1], sources: {}}}),
    [/\(\+0\.4 points\) and Tipping Point’s models, which the forecast averages in, moving toward the Democrats \(\+0\.3 points\)\./], [/which moved both models/]],
  // Tipping Point changes how its approval average reads polls of voters: the polls it brings in are not new polls.
  ['Tipping Point counts polls of voters again, with a note in the method log', day({shown: [69, 62], chance: [68.5, 61.7], parts: [{key: 'approval', d: -0.04}, {key: 'models', d: -0.028}]},
    {approval: A({net: [-30.8, -26.1], added: [poll('Morning Consult', '2026-11-29', 38.6, 57.7), poll('Emerson College', '2026-11-16', 34.9, 54.6)], basis: ['left out', 'adjusted']}),
     models: {enns: [52.0, 51.5], desart: [49.846, 49.846]}, method: ['The approval figure this forecast reads from Tipping Point now counts polls of registered and likely voters too, adjusted to all adults, where before only polls of all adults counted. Details follow.']}),
    [/fell from 69% to 62%/, /the method changed/i, /The approval figure this forecast reads from Tipping Point now counts polls of registered and likely voters too, adjusted to all adults, where before only polls of all adults counted/],
    [/new approval poll/i, /came in/, /Details follow/]],
  ['Tipping Point counts polls of voters again, with no note', day({}, {approval: A({net: [-30.8, -26.1], added: [poll('Morning Consult', '2026-11-29', 38.6, 57.7)], basis: ['left out', 'adjusted']})}),
    [/Tipping Point’s approval average now counts every pollster, with polls of registered and likely voters adjusted to all adults, where before it counted only polls of all adults/], [/new approval poll/i, /came in/]],
  // Tipping Point pools the polls of its trailing window, as the paper pools its own: not the official window opening.
  ['Tipping Point pools its trailing window, with no note', day({}, {approval: A({net: [-26.6, -27.9], added: [poll('YouGov', '2026-10-23', 39, 57)], pooled: [false, true],
     official: [false, false], window: ['2026-10-03', '2026-12-02'], window_days: 60, span: [30, 60]})}),
    [/Tipping Point’s approval average now pools every poll of the last 60 days, each by its size alone, as the paper behind its approval model pools its own window, where before it took each pollster’s latest poll of the last 30 days, newer polls counting more\./],
    [/official window/, /came in/, /new approval poll/i]],
  ['Tipping Point pools its trailing window, with a note in the method log', day({}, {approval: A({net: [-26.6, -27.9], added: [poll('YouGov', '2026-10-23', 39, 57)], pooled: [false, true],
     official: [false, false], window: ['2026-10-03', '2026-12-02'], window_days: 60, span: [30, 60]}), method: ['Tipping Point now pools its approval polls. Details follow.']}),
    [/the method changed/i, /Tipping Point now pools its approval polls/], [/official window/, /came in/, /Details follow/, /pools every poll of the last 60 days/]],
  ['the official window opens, on a record that says so', day({}, {approval: A({pooled: [false, true], official: [false, true], window: ['2028-06-01', '2028-06-20'], window_days: 19, span: [60, 19]})}),
    [/The approval average moved to the official window, which began June 1: every poll in it counts, by its size alone\./], [/pools every poll of the last/]],
  ['Tipping Point follows the paper’s own sources, with no note', day({}, {approval: A({net: [-30.8, -26.6], left: [poll('Ipsos', '2026-11-16', 32, 66)], basis: ['left out', 'paper']})}),
    [/Tipping Point’s approval average now counts the surveys the paper’s own approval figures come from, where before it counted only polls of all adults/], [/taken out/, /new approval poll/i]],
];
let bad = 0;
for (const [name, C, must, no = []] of cases) {
  let t; try { t = changedText(C); } catch (e) { bad++; console.error('FAIL ' + name + ': threw ' + e.message); continue; }
  must.forEach(r => { if (!r.test(t)) { bad++; console.error('FAIL ' + name + ': missing ' + r + '\n  ' + t); } });
  no.forEach(r => { if (r.test(t)) { bad++; console.error('FAIL ' + name + ': should not say ' + r + '\n  ' + t); } });
  if (/undefined|NaN|null|\[object/.test(t)) { bad++; console.error('FAIL ' + name + ': ' + t); }
  if (process.argv.includes('-v')) console.log('[' + name + '] ' + t + '\n');
}
if (bad) process.exit(1);
console.log('ok ("What changed" on ' + cases.length + ' different days)');
