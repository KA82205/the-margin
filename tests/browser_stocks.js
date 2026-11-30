// The Research tab's stock market study, read from the built page: every election drawn as a bar and as a point, the
// rule's misses in bold, its sentences written from the record, and nothing about 2028.
//   node tests/browser_stocks.js
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
const root = path.join(__dirname, '..'), page = path.join(root, 'docs/index.html');
const S = JSON.parse(fs.readFileSync(path.join(root, 'data/research.json'))).stocks;
const fail = m => { console.error('FAIL: ' + m); process.exit(1); };
const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
(async () => {
  const b = await chromium.launch();
  try {
    for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
      const p = await (await b.newContext({viewport: vp})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
      await p.goto('file://' + page + '#research'); await p.waitForTimeout(900);
      const s = await p.evaluate(() => ({ years: [...document.querySelectorAll('#sxy .rw:not(.hd)')].map(r => +r.querySelector('.yr').textContent),
        bold: [...document.querySelectorAll('#sxy .rw.miss')].map(r => +r.querySelector('.yr').textContent), open: document.querySelectorAll('#sxy i.open').length,
        points: document.querySelectorAll('#sxs .pt').length, edge: document.querySelectorAll('#sxs path.pt').length, table: document.querySelectorAll('#sx-t tbody tr').length,
        keys: document.getElementById('sx-keys').textContent, p1: document.getElementById('p-sx').textContent, p2: document.getElementById('p-sx2').textContent,
        p2b: document.getElementById('p-sx2b').textContent, p3: document.getElementById('p-sx3').textContent, all: document.getElementById('s-stocks').textContent,
        toc: [...document.querySelectorAll('#toc button')].some(b => /stock market call the election/.test(b.textContent)), over: document.documentElement.scrollWidth - innerWidth }));
      if (s.years.join() !== S.years.map(x => x.year).join()) fail('elections drawn ' + s.years);
      if (s.bold.join() !== S.missed.join() || s.open !== S.years.filter(x => !x.kept).length) fail('misses in bold ' + s.bold + ', open bars ' + s.open);
      if (s.points !== S.n || s.edge !== S.years.filter(x => x.change < -12 || x.change > 12).length || s.table !== S.n || !s.toc) fail('points, the edge, the table or the list of studies ' + JSON.stringify([s.points, s.edge, s.table, s.toc]));
      if (!s.keys.includes(S.right + ' of ' + S.n) || !s.keys.includes(S.agree.right + ' of ' + S.agree.n) || !s.keys.includes(S.split.stocks.length + ' to ' + S.split.approval.length)) fail('tiles: ' + s.keys);
      if (!s.p1.includes('called the winner in ' + S.right + ' of ' + S.n + ' elections, missing in ' + list(S.missed.map(String)))) fail('first paragraph: ' + s.p1);
      if (!/0\.1% below July in 2000 and 0\.04% below in 2020/.test(s.p2) || !s.p2b.includes('approval alone called ' + S.approval_right + ' of ' + S.n) || !s.p2b.includes('stocks were right six times (' + list(S.split.stocks.map(String)) + ')')) fail('second paragraphs: ' + s.p2 + ' / ' + s.p2b);
      if (!s.p3.includes('in 1948 (−4) and 2004 (−1)') || !s.p3.includes('1968 (−7), 1980 (−27) and 2024 (−20)') || !/about 7 points under water/.test(s.p3)) fail('third paragraph: ' + s.p3);
      if (/2028/.test(s.all)) fail('the study speaks of 2028');
      if (s.over > 0 || errs.length) fail('width or errors ' + JSON.stringify([s.over, errs]));
      // a row and a point name the election on hover
      await p.hover('#sxy [data-sx="2"]'); await p.waitForTimeout(150);
      const t1 = await p.evaluate(() => [...document.querySelectorAll('body > div')].some(d => !d.hidden && /1956: Eisenhower for the Republicans/.test(d.textContent) && /The rule missed/.test(d.textContent)));
      if (vp.width > 640 && !t1) fail('the row has no tip');
    }
  } finally { await b.close(); }
  console.log('ok (the stock market study: ' + S.n + ' elections, ' + S.right + ' called, its misses in bold, its sentences from the record, nothing about 2028)');
})();
