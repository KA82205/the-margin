// The Research tab's PollyVote study, read from the built page: every election and every kind of forecast drawn, the
// sentences written from the record, the 2028 forecast shown once one has been read and not before.
//   node tests/browser_pollyvote.js
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const root = path.join(__dirname, '..'), page = path.join(root, 'docs/index.html');
const R = JSON.parse(fs.readFileSync(path.join(root, 'data/research.json'))).pollyvote;
const fail = m => { console.error('FAIL: ' + m); process.exit(1); };
const html = fs.readFileSync(page, 'utf8'), at = html.indexOf('const DATA = '), end = html.indexOf(';\n', at);
if (at < 0 || end < 0) fail('no data in the page');
const DATA = JSON.parse(html.slice(at + 'const DATA = '.length, end));
// a copy of the page with a 2028 reading in hand, shaped as update.py keeps it
const withReading = path.join(root, 'docs', '.pollyvote_test.html');
fs.writeFileSync(withReading, html.slice(0, at) + 'const DATA = ' + JSON.stringify(Object.assign({}, DATA, {pollyvote_2028: {names: ['Newsom', 'Vance'], share: [51.23, 48.77], ev: [281.4, 256.6], updated: 'October 1, 2027, 6:00 AM EST', read: '2027-10-01'}})) + html.slice(end));
(async () => {
  const b = await chromium.launch();
  try {
    for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
      const p = await (await b.newContext({viewport: vp})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
      await p.goto('file://' + page + '#research'); await p.waitForTimeout(900);
      const s = await p.evaluate(() => ({ years: [...document.querySelectorAll('#pvy .rw:not(.hd)')].map(r => r.querySelector('.yr').firstChild.textContent),
        bold: [...document.querySelectorAll('#pvy .w b')].map(b => b.textContent), kinds: [...document.querySelectorAll('#pvm .rw:not(.hd)')].map(r => r.dataset.pk),
        on: [...document.querySelectorAll('#pvm .rw.on')].map(r => r.dataset.pk), table: document.querySelectorAll('#pvm-t tbody tr').length, toc: [...document.querySelectorAll('#toc button')].some(b => /average of forecasts/.test(b.textContent)),
        p1: document.getElementById('p-pv').textContent, p2: document.getElementById('p-pv2').textContent, p3: document.getElementById('p-pv3').textContent, keys: document.getElementById('pv-keys').textContent,
        over: document.documentElement.scrollWidth - innerWidth }));
      if (s.years.join() !== R.years.map(x => x.year).join()) fail('elections drawn ' + s.years);
      if (s.bold.length !== R.years.filter(x => !x.presidency).length || !s.bold.some(t => /^Harris, lost$/.test(t))) fail('leaders who lost, in bold: ' + s.bold);
      if (s.kinds.length !== R.kinds.length || s.on.join() !== 'pollyvote' || s.kinds[0] !== 'citizens') fail('kinds drawn ' + s.kinds + ' / ' + s.on);
      if (s.table !== R.both.length || !s.toc) fail('the table or the list of studies');
      const f1 = v => (Math.round(v * 10) / 10).toFixed(1), K = Object.fromEntries(R.kinds.map(k => [k.kind, k]));
      if (!s.p1.includes(f1(R.miss) + ' points on average') || !/Clinton in 2016 won the vote and lost the Electoral College, and in 2024 it had Harris ahead\./.test(s.p1)) fail('first paragraph: ' + s.p1);
      if (!s.p2.includes('missed the result by ' + f1(K.pollyvote.days100) + ' points') || !s.p2.includes('at ' + f1(K.citizens.days100) + ' over the 100 days')) fail('second paragraph: ' + s.p2);
      if (!/three of its four parts had Harris ahead/.test(s.p3) || !/had not begun forecasting 2028/.test(s.p3) || /latest forecast of 2028/.test(s.p3)) fail('third paragraph: ' + s.p3);
      if (!s.keys.includes(R.popular + ' of ' + R.n) || s.over > 0 || errs.length) fail('tiles, width or errors ' + JSON.stringify([s.keys, s.over, errs]));
      // the same page with a 2028 reading in hand
      await p.goto('file://' + withReading + '#research'); await p.waitForTimeout(900);
      const t = await p.evaluate(() => document.getElementById('p-pv3').textContent);
      if (!/latest forecast of 2028, updated October 1, 2027, 6:00 AM EST: Newsom 51\.2% and Vance 48\.8% of the two-party vote, with 281 and 257 electoral votes/.test(t) || /had not begun/.test(t)) fail('2028 reading: ' + t);
      if (errs.length) fail(errs.join('; '));
    }
  } finally { fs.unlinkSync(withReading); await b.close(); }
  console.log('ok (the PollyVote study: ' + R.years.length + ' elections, ' + R.kinds.length + ' kinds, its sentences from the record, a 2028 reading shown only once read)');
})();
