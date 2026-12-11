// The Research tab's study of the early leaders in the nomination races, read from the built page: every race with polls
// a year out drawn at its leader's share, filled if they won, the sentences written from the record, the table of every
// stage, and the 2028 races as the daily reading gives them (here a stand-in reading put into a copy of the page).
//   node tests/browser_frontrunners.js
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs'); const os = require('os');
const root = path.join(__dirname, '..'), page = path.join(root, 'docs/index.html');
const Q = JSON.parse(fs.readFileSync(path.join(root, 'data/research.json'))).frontrunners;
const fail = m => { console.error('FAIL: ' + m); process.exit(1); };
const of = c => c.won + ' of ' + c.n;
(async () => {
  const b = await chromium.launch();
  const html = fs.readFileSync(page, 'utf8'), at = html.indexOf('const DATA = '), end = html.indexOf(';\n', at); if (at < 0 || end < 0) fail('no data in the page');
  const data = JSON.parse(html.slice(at + 13, end)); if (!('frontrunners_2028' in data)) fail('no reading of the 2028 races in the page data');
  const live = data.frontrunners_2028 && data.frontrunners_2028.shown ? ['D', 'R'].filter(p => data.frontrunners_2028.shown[p] && data.frontrunners_2028.shown[p].leader).length : 0;
  const Y = Q.stages.year, yr = Q.races.filter(r => r.stages.year.n), won = yr.filter(r => r.stages.year.won).length;
  try {
    for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
      const p = await (await b.newContext({viewport: vp})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
      await p.goto('file://' + page + '#research'); await p.waitForTimeout(900);
      const s = await p.evaluate(() => ({ rows: document.querySelectorAll('#frd [data-fr]').length, filled: [...document.querySelectorAll('#frd [data-fr] circle')].filter(c => c.getAttribute('fill') !== 'var(--bg)').length,
        keys: document.getElementById('fr-keys').textContent, p: ['p-fr', 'p-fr2', 'p-fr3', 'p-fr-now', 'p-fr4'].map(id => document.getElementById(id).textContent),
        table: document.querySelectorAll('#fr-t tbody tr').length, won: document.querySelectorAll('#fr-t td.won').length,
        toc: [...document.querySelectorAll('#toc button')].some(b => /early leader in the primary polls/.test(b.textContent)), over: document.documentElement.scrollWidth - innerWidth }));
      if (s.rows !== yr.length + live || s.filled !== won || !s.toc) fail('rows, filled dots or the list of studies ' + JSON.stringify([s.rows, s.filled, s.toc, yr.length, live]));
      if (s.table !== Q.races.length + live || s.won !== ['year', 'six', 'eve'].reduce((a, k) => a + Q.races.filter(r => r.stages[k].won).length, 0)) fail('the table: ' + JSON.stringify([s.table, s.won]));
      if (!s.keys.includes(of(Y.all)) || !s.keys.includes(of(Y.share40)) || !s.keys.includes(of(Y.share_under30))) fail('tiles: ' + s.keys);
      if (!s.p[0].includes('the 18 nomination races since 1972') || !s.p[0].includes('ten Democratic and eight Republican') || !s.p[0].includes('the leader won the nomination 10 times')) fail('first paragraph: ' + s.p[0]);
      if (!s.p[1].includes('Ronald Reagan in 1980, Bob Dole in 1996, Al Gore in 2000, George W. Bush in 2000, Hillary Clinton in 2016, Joe Biden in 2020 and Donald Trump in 2024') ||
          !s.p[1].includes('two won (Walter Mondale in 1984 and George H. W. Bush in 1988)') || !s.p[1].includes('only Mitt Romney in 2012 won')) fail('second paragraph: ' + s.p[1]);
      if (!s.p[2].includes('win 9 of 17 times') || !s.p[2].includes('11 of 18') || !s.p[2].includes('6 of 8 times a year out, against 4 of 9') ||
          !s.p[2].includes('second in three (John Kerry in 2004, Barack Obama in 2008 and John McCain in 2008)')) fail('third paragraph: ' + s.p[2]);
      if (!/None of this is part of the forecast\.$/.test(s.p[4])) fail('the close: ' + s.p[4]);
      if (s.over > 0 || errs.length) fail('width or errors ' + JSON.stringify([s.over, errs]));
      if (vp.width > 640) {                         // a race sums itself up
        const i = await p.evaluate(() => [...document.querySelectorAll('#frd [data-fr]')].find(g => /^1988 D/.test(g.querySelector('text').textContent)).dataset.fr);
        await p.hover('#frd [data-fr="' + i + '"] circle'); await p.waitForTimeout(150);
        const t = await p.evaluate(() => document.getElementById('tip').textContent);
        if (!/1988 Democrats/.test(t) || !/A year out: Gary Hart, 37\.5%, ahead of .* by 21\.0 points/.test(t) || !/The nominee: Michael Dukakis/.test(t)) fail('the tip of a race: ' + t);
      }
    }
    // the 2028 races, from a stand-in reading: the Democrats' leader below 30%, the Republicans' between 30 and 40
    const g = (name, share, second, lead, n) => ({n, leader: name.split(' ').pop(), name, share, second: second.split(' ').pop(), second_name: second, second_share: share - lead, lead,
      means: [[name.split(' ').pop(), name, share, n], [second.split(' ').pop(), second, share - lead, n]], last: '2027-02-20', polls: 140,
      stages: {year: {n: 12, leader: name.split(' ').pop(), name, share: share + 1, second: second.split(' ').pop(), second_name: second, second_share: share - lead, lead: lead + 1, opens: '2026-11-23', closes: '2027-03-23', done: false, means: []}}});
    data.frontrunners_2028 = {read: '2027-02-21', shown: {read: '2027-02-21', first: '2028-01-17', D: g('Ann Able', 21.5, 'Bo Baker', 7.2, 18), R: g('Cy Carter', 34.1, 'Di Dunn', 3.3, 16)}};
    const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'fr-')), 'index.html');
    fs.writeFileSync(tmp, html.slice(0, at + 13) + JSON.stringify(data) + html.slice(end));
    const p = await (await b.newContext({viewport: {width: 1280, height: 900}})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
    await p.goto('file://' + tmp + '#research'); await p.waitForTimeout(900);
    const n = await p.evaluate(() => ({ text: document.getElementById('p-fr-now').textContent, rows: [...document.querySelectorAll('#fr-now tbody tr')].map(r => r.textContent),
      shown: !document.getElementById('fr-now-w').hidden, chart: [...document.querySelectorAll('#frd [data-fr]')].map(g => g.querySelector('text').textContent).filter(t => /^2028/.test(t)),
      table: [...document.querySelectorAll('#fr-t tr.now')].map(r => r.textContent) }));
    if (!n.shown || n.rows.length !== 6 || !/Ann Able21\.5%18/.test(n.rows[1])) fail('the table of the 2028 races: ' + JSON.stringify(n.rows));
    if (n.chart.length !== 2 || !/2028 D · Ann Able/.test(n.chart[0])) fail('the 2028 rows of the chart: ' + n.chart);
    if (n.table.length !== 2 || !/Able 22\.5 \+8\.2 so far/.test(n.table[0]) || !/not yet/.test(n.table[0])) fail('the 2028 rows of the table: ' + n.table);
    if (!/Ann Able leads the Democrats with 21\.5%, 7\.2 points ahead of Bo Baker, and Cy Carter leads the Republicans with 34\.1%/.test(n.text) ||
        !n.text.includes('leaders a year out with less than 30% won ' + of(Y.share_under30) + ' times, and those with 30 to 40%, ' + of(Y.share30)) ||
        !/Counting back from January 17, 2028 .* the year-out window runs from November 23, 2026 to March 23, 2027, and is still filling/.test(n.text) || !/Read from Wikipedia on February 21, 2027/.test(n.text) || errs.length) fail('the text: ' + n.text + ' ' + errs);
    // later, with the year-out window closed and the six-month one open: the chart shows the year-out leader, the text the six-month record
    const six = (g, sh) => Object.assign(g, {stages: {year: Object.assign({}, g.stages.year, {done: true, share: sh}), six: Object.assign({}, g.stages.year, {opens: '2027-05-22', closes: '2027-09-20', done: false})}});
    data.frontrunners_2028 = {read: '2027-06-15', shown: {read: '2027-06-15', first: '2028-01-17', D: six(g('Ann Able', 21.5, 'Bo Baker', 7.2, 18), 24.4), R: six(g('Cy Carter', 34.1, 'Di Dunn', 3.3, 16), 41.2)}};
    const tmp2 = path.join(path.dirname(tmp), 'later.html'); fs.writeFileSync(tmp2, html.slice(0, at + 13) + JSON.stringify(data) + html.slice(end));
    await p.goto('file://' + tmp2 + '#research'); await p.waitForTimeout(900);
    const m = await p.evaluate(() => ({ text: document.getElementById('p-fr-now').textContent, right: [...document.querySelectorAll('#frd [data-fr]')].filter(g => /^2028/.test(g.querySelector('text').textContent)).map(g => g.textContent),
      cx: [...document.querySelectorAll('#frd [data-fr]')].filter(g => /^2028/.test(g.querySelector('text').textContent)).map(g => +g.querySelector('circle').getAttribute('cx')) }));
    const S6 = Q.stages.six;
    if (!m.text.includes('leaders six months out with less than 30% won ' + of(S6.share_under30) + ' times, and those with 30 to 40%, ' + of(S6.share30)) ||
        !/the six-month window runs from May 22, 2027 to September 20, 2027, and is still filling/.test(m.text)) fail('the text at six months: ' + m.text);
    if (!m.right.every(t => /a year out$/.test(t)) || !(m.cx[1] > m.cx[0])) fail('the 2028 rows once the year-out window has closed: ' + JSON.stringify(m));
  } finally { await b.close(); }
  console.log('ok (early leaders: ' + yr.length + ' races drawn a year out, ' + won + ' leaders who won filled in, the sentences from the record, every stage in the table, the 2028 races from a reading)');
})();
