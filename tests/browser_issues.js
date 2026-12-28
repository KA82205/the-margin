// The Research tab's study of issues and leaders, read from the built page: the model's nine forecasts, how often the party
// ahead on the issues won at each distance, and the estimate of 2028 with its chart and its polls, as they are today and as
// they will be later (stand-in polls put through issues.py and into a copy of the page): once the polls start to count, with
// the two nominees' leadership measured and Graefe's own forecast published, with no poll in a year, and after Election Day.
//   node tests/browser_issues.js [folder for pictures]
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs'); const os = require('os'); const { execFileSync } = require('child_process');
const root = path.join(__dirname, '..'), page = path.join(root, 'docs/index.html'), pics = process.argv[2];
const Q = JSON.parse(fs.readFileSync(path.join(root, 'data/research.json'))).issues;
const fail = m => { console.error('FAIL: ' + m); process.exit(1); };
const need = (text, re, what) => { if (!re.test(text)) fail(what + ': ' + text); };
// the estimate as issues.py would make it on a day, from polls [last day, Democrats, Republicans] and leader polls
const at = (day, polls, leaders) => JSON.parse(execFileSync('python3', ['-c', `
import sys, json, tempfile; sys.path.insert(0, '.')
import issues as I
day, polls, leaders = json.loads(sys.argv[1]); d = tempfile.mkdtemp()
I.save('monthly.csv', [dict(zip(I.MONTHLY_FIELDS, (str(i), p[0], p[0], 1500, p[1], p[2], 100 - p[1] - p[2]))) for i, p in enumerate(polls)], I.MONTHLY_FIELDS, d)
I.save('gallup.csv', [], I.GALLUP_FIELDS, d); I.save('leaders.csv', [dict(zip(I.LEADER_FIELDS, (p[0], 'A poll', p[1], p[2], 'x'))) for p in leaders], I.LEADER_FIELDS, d)
print(json.dumps(dict(I.build(day, d, None, None), read=day)))`, JSON.stringify([day, polls, leaders || []])], {cwd: root}).toString());
const monthly = (n, d, r) => Array.from({length: n}, (_, i) => { const m = 11 + i; return [`${2026 + Math.floor((m - 1) / 12)}-${String((m - 1) % 12 + 1).padStart(2, '0')}-13`, d(i), r(i)]; });
(async () => {
  const b = await chromium.launch(); const html = fs.readFileSync(page, 'utf8'), a = html.indexOf('const DATA = '), end = html.indexOf(';\n', a); if (a < 0 || end < 0) fail('no data in the page');
  const data = JSON.parse(html.slice(a + 13, end)); if (!('issues_2028' in data) || !('graefe_2028' in data)) fail('no estimate of 2028 in the page data');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'is-'));
  const look = async (name, S, G, vp) => { const file = path.join(dir, name + '.html');
    fs.writeFileSync(file, html.slice(0, a + 13) + JSON.stringify(Object.assign({}, data, {issues_2028: S, graefe_2028: G || null})) + html.slice(end));
    const p = await (await b.newContext({viewport: vp || {width: 1280, height: 900}, deviceScaleFactor: 2})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message)); await p.route(/^https?:/, r => r.abort());
    await p.goto('file://' + file + '#research'); await p.waitForTimeout(700);
    const s = await p.evaluate(() => { const T = id => (document.getElementById(id) || {}).textContent;
      const box = [...document.querySelectorAll('#is28 text')].map(t => [t.textContent, t.getBoundingClientRect()]).filter(x => x[0]), hit = [];
      box.forEach((x, i) => box.slice(i + 1).forEach(y => { const u = x[1], v = y[1]; if (u.left < v.right - 1 && v.left < u.right - 1 && u.top < v.bottom - 2 && v.top < u.bottom - 2) hit.push(x[0] + ' / ' + y[0]); }));
      const svg = document.querySelector('#is28 svg'), fr = svg && svg.getBoundingClientRect();
      return {all: ['p-is', 'p-isb', 'p-is2', 'p-is-now', 'p-is-now2', 'p-is3', 'p-is4', 'p-is5'].map(T), keys: T('is-keys'), two: [...document.querySelectorAll('#is28-keys > div')].map(e => e.innerText.replace(/\s+/g, ' ')), rows: document.querySelectorAll('#isy [data-is]').length, cols: [...document.querySelectorAll('#isd [data-ix] em')].map(e => e.innerText.replace(/\s/g, ' ')),
        dots: document.querySelectorAll('#is28 [data-ir]').length, polls: document.querySelectorAll('#is28-t tbody tr').length, chart: svg ? svg.textContent : '', cap: T('is28-cap'), legend: T('is28-lg'), hit, out: box.filter(x => fr && (x[1].right > innerWidth || x[1].left < 0)).map(x => x[0]),
        toc: [...document.querySelectorAll('#toc button')].some(x => /issues and the leaders decide/.test(x.textContent)), over: document.documentElement.scrollWidth - innerWidth}; });
    if (errs.length || s.over > 0) fail(name + ': errors or width ' + JSON.stringify([errs, s.over])); if (s.hit.length || s.out.length) fail(name + ': labels run into each other or out of the chart ' + JSON.stringify([s.hit, s.out]));
    if (/undefined|NaN|null|\[object/.test(s.all.join(' ') + (s.cap || '') + s.chart + (s.legend || ''))) fail(name + ': a gap in the text ' + s.all.join(' | ') + s.cap);
    if (pics) { await p.addStyleTag({content: 'nav{position:static!important}'}); const f = await p.$('#is28-f'); if (f) await f.screenshot({path: path.join(pics, name + (vp ? '_phone' : '') + '.png')}); }
    return [s, p]; };
  try {
    for (const vp of [null, {width: 390, height: 844}]) {
      const [s, p] = await look('today', data.issues_2028, data.graefe_2028, vp), S = data.issues_2028;
      if (s.rows !== 9 || s.cols.length !== Q.by_days.length || !s.toc) fail('the forecasts, the columns or the list of studies ' + JSON.stringify([s.rows, s.cols, s.toc]));
      if (s.cols[s.cols.length - 1] !== (vp ? '18/19' : '18 of 19') || s.cols[0] !== (vp ? '8/19' : '8 of 19')) fail('the columns: ' + s.cols);
      need(s.keys, /0\.9 points.*1992 to 2024.*18 of 19.*8 of 19/, 'the tiles'); need(s.all[0], /97% of the differences/, 'the first paragraph');
      need(s.all[1], /the nine elections since 1992, worked out afterward to 2008 and published by Graefe from 2012, missed the two-party vote by 0\.9 points.*all nine times and the next president seven times: Gore in 2000 and Clinton in 2016 won the vote/, 'the record');
      need(s.all[2], /All four .* 0\.7 points off on average, against 1\.6\. .*explain 34% .*won the White House in 18 of 19 elections, all but 1948 \(there was no reading in 2000\)\. .*won 8 of 19/, 'how late the issues tell');
      need(s.all[5], /4\.8 points on average, against 4\.0 with no polls at all.*from 4\.2 to 3\.2/, 'why the polls wait');
      need(s.all[6], /^At a steady weight, not enough\. .*Over the five elections since 2008 .*fell from 0\.7 points to 0\.4, but mixing in a plain 50–50 instead brought it to 0\.5, and going back to 1976 it made no difference\.$/, 'a steady share of the forecast');
      need(s.all[7], /^At a weight that grows, yes, a little\. .*a hundred days before the vote, to half of what .*The polls kept their weight\. .*fell from 1\.0 points to 0\.6, closer in all five elections since 2008\. .*closer in 7 of 8 elections since 1992 and 10 of 12 elections since 1976, though there a plain 50–50 in its place did about as well\. It called no more winners\. .*they start to count on July 30, 2028\. The leaders do not.*The best guess above is this page’s own and is not part of the forecast\.$/, 'a share that grows, which the forecast uses');
      if (s.two.length !== 3 || !/^(Democrats|Republicans) \d\d\.\d%|^Even/.test(s.two[0]) || !/if the vote were today, going by today’s polls$/.test(s.two[0]) || !/the best guess for November 2028/.test(s.two[1]) || !/in eight cases of ten$/.test(s.two[2])) fail('the two numbers and the range: ' + s.two.join(' | '));
      need(s.all[3], /^The first number is about today, the second about November 2028\./, 'what the two numbers are');
      if (s.dots !== S.readings.length || s.polls !== S.readings.length) fail('a dot and a row a poll: ' + [s.dots, s.polls, S.readings.length]);
      if (!vp) { await p.hover('#is28 [data-ir="0"] .pt'); await p.waitForTimeout(120); need(await p.evaluate(() => document.getElementById('tip').textContent), /May 6, 2025.*Democrats 42%, Republicans 38%/, 'the tip of a poll');
        await p.hover('#isd [data-ix="0"]'); await p.waitForTimeout(120); need(await p.evaluate(() => document.getElementById('tip').textContent), /Two years before.*8 of 19 times.*No reading: 1956/, 'the tip of a distance'); }
    }
    const L = [['2026-11-13', 51, 33]], steady = monthly(24, i => 48 - i % 3, i => 36 + i % 2), later = steady.filter(p => p[0] <= '2028-06-01');
    for (const vp of [null, {width: 390, height: 844}]) {
      let [s] = await look('waiting', at('2027-08-01', monthly(9, () => 40, () => 44)), null, vp);           // the Republicans ahead, the polls not counting yet
      need(s.two.join(' | '), /^Republicans 5\d\.\d% if the vote were today.* \| Democrats 50\.6% the best guess for November 2028, close to even \| 46% to 55%/, 'the Republicans ahead today'); need(s.all[3], /has the Republicans ahead on the issues, 44% to 40%\. But this far from an election.*no more often than a coin flip.*49\.4% on average in the eight elections since 1952, close to even\. From January 12, 2028, it moves toward the polls.*on Election Day the two numbers are the same\.$/, 'before the polls count'); need(s.all[4], /is left even until both parties have nominees/, 'the leaders even');
      [s] = await look('counting', at('2028-06-01', later), null, vp);                                      // 159 days out: 47% of the way
      need(s.all[3], /Since January 12, 2028, it has moved toward the polls a little each day, and it is now 47% of the way there\. On Election Day the two numbers will be the same\.$/, 'once the polls count'); need(s.all[5], /this page looks for his forecast each day/, 'no forecast of his yet');
      const led = [['2028-08-20', 44, 47], ['2028-09-14', 45, 46]], G = {names: ['Able', 'Carter'], share: [50.24, 49.76], ev: null, updated: 'September 19, 2028, 05:51 PM EST'};
      [s] = await look('both_halves', at('2028-09-20', steady.filter(p => p[0] <= '2028-09-20'), led), G, vp);
      need(s.all[4], /On the model’s other half, who is the stronger leader, the polls have the Republican ahead, with 51\.\d% of those who choose/, 'the leaders measured'); need(s.all[5], /Graefe’s own forecast of 2028, updated September 19, 2028, 05:51 PM EST: Able 50\.2% and Carter 49\.8%/, 'his own forecast');
      [s] = await look('after', at('2029-02-01', steady.filter(p => p[0] <= '2028-11-07'), led), G, vp);
      need(s.all[3], /Over the last 300 days it moved to the polls, and on Election Day the two numbers were the same\.$/, 'after the election'); need(s.two.join(' | '), /what the polls gave on Election Day \| .*the last best guess, on Election Day/, 'the last best guess'); if (/today|looked for every day|is now/i.test(s.two.join(' ') + s.all.slice(3).join(' ')) || /never move/.test(s.legend)) fail('still speaking of today: ' + s.all.slice(3).join(' ') + s.legend);
      [s] = await look('no_polls', at('2028-03-01', L), null, vp);
      need(s.all[3], /No poll has asked about the issues in the last year, so there is only the best guess, and it rests on its starting point alone/, 'no poll in a year'); if (s.two.length !== 2) fail('a number for today without a poll: ' + s.two);
      [s] = await look('even', at('2027-02-01', [['2026-11-13', 51, 33], ['2027-01-20', 40, 40]]), null, vp); need(s.all[3], /has the parties even on the issues, at 40% each/, 'a tie');
    }
    const [none] = await look('none', null, null); need(none.all[3], /will appear here once there are polls/, 'nothing to make it from'); need(none.all[7], /^At a weight that grows, yes, a little\..*is not part of the forecast\.$/, 'the test of adding it, without polls');
  } finally { await b.close(); }
  console.log('ok (issues and leaders: nine forecasts, ' + Q.by_days.length + ' distances, the estimate of 2028 today and in six later states, on a desktop and a phone)');
})();
