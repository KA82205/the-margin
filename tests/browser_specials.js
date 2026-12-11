// The Research tab's study of special elections, read from the built page: every election drawn with its specials, the
// elections where they had the wrong party ahead in bold, the sentences written from the record, the full table, and the
// specials held since 2026 as the daily reading gives them (here a stand-in reading put into a copy of the page).
//   node tests/browser_specials.js
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs'); const os = require('os');
const root = path.join(__dirname, '..'), page = path.join(root, 'docs/index.html');
const Q = JSON.parse(fs.readFileSync(path.join(root, 'data/research.json'))).specials;
const fail = m => { console.error('FAIL: ' + m); process.exit(1); };
const f1 = v => (Math.round(v * 10) / 10).toFixed(1);
(async () => {
  const b = await chromium.launch();
  try {
    const wrong = Q.cycles.filter(c => (c.mean > 50) !== (c.result > 50)).map(c => c.year);
    for (const vp of [{width: 1280, height: 900}, {width: 390, height: 844}]) {
      const p = await (await b.newContext({viewport: vp})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
      await p.goto('file://' + page + '#research'); await p.waitForTimeout(900);
      const s = await p.evaluate(() => ({ rows: document.querySelectorAll('#spd [data-sp-row]').length, dots: document.querySelectorAll('#spd [data-sp]').length,
        bold: [...document.querySelectorAll('#spd [data-sp-row] text.axb')].map(t => t.textContent), table: document.querySelectorAll('#sp-t tbody tr:not(.yr)').length,
        keys: document.getElementById('sp-keys').textContent, p: ['p-sp', 'p-sp2', 'p-sp3', 'p-sp4', 'p-sp-now'].map(id => document.getElementById(id).textContent),
        bars: [...document.querySelectorAll('#spm .rw:not(.hd) .bw span')].map(x => x.textContent), nowTable: !document.getElementById('sp-now-w').hidden,
        toc: [...document.querySelectorAll('#toc button')].some(b => /special elections predict/.test(b.textContent)), over: document.documentElement.scrollWidth - innerWidth }));
      if (s.rows !== Q.cycles.length || s.dots !== Q.n || s.table !== Q.held || !s.toc) fail('rows, specials, the table or the list of studies ' + JSON.stringify([s.rows, s.dots, s.table, s.toc]));
      if (s.bold.length !== wrong.length || !s.bold.every((t, i) => t.includes(String(wrong[i]).slice(2)))) fail('in bold ' + s.bold + ' (wrong side: ' + wrong + ')');
      const S = Q.scores;
      if (!s.keys.includes(S.mean.winner + ' of ' + S.mean.n) || !s.keys.includes(f1(S.mean.miss) + ' points') || !s.keys.includes(f1(S.approval.miss) + ' points')) fail('tiles: ' + s.keys);
      if (!s.p[0].includes('the ' + Q.n + ' special elections to the House from 1997 to 2026')) fail('first paragraph: ' + s.p[0]);
      if (!s.p[1].includes('pointed to 56.9% for the Democrats, and the House vote gave them 57.2%') || !s.p[1].includes('from four specials all in Republican seats') ||
          !s.p[1].includes('from two Democratic wins in Republican seats') || !s.p[1].includes('in seven of the 15 elections')) fail('second paragraph: ' + s.p[1]);
      if (!s.p[2].includes('missed the House vote by ' + f1(S.mean.miss) + ' points') || !s.p[2].includes('(' + f1(S.last.miss) + ')') || !s.p[2].includes(f1(S.blend10.miss) + ' with a tenth')) fail('third paragraph: ' + s.p[2]);
      if (!s.p[3].includes('about seven before a typical election') || !s.p[3].includes('none of the eleven specials before November changed party')) fail('fourth paragraph: ' + s.p[3]);
      if (s.bars.join() !== [S.mean, S.june, S.last, S.approval, S.blend10, S.blend25].map(q => f1(q.miss)).join()) fail('bars ' + s.bars);
      if (s.over > 0 || errs.length) fail('width or errors ' + JSON.stringify([s.over, errs]));
      if (vp.width > 640) {                         // a special names itself on hover, an election sums itself up
        await p.hover('#spd [data-sp] .dot'); await p.waitForTimeout(150);
        const t1 = await p.evaluate(() => document.getElementById('tip').textContent);
        if (!/New Mexico.s 3rd, May 13, 1997/.test(t1) || !/Points to 44\.2%/.test(t1)) fail('the tip of a special: ' + t1);
      }
    }
    // the specials since 2026, from a stand-in reading: one read, one left out, one still to come
    const html = fs.readFileSync(page, 'utf8'), stand = {read: '2027-03-10', shown: [
      {date: '2027-03-02', name: "Oklahoma's 1st", cycle: 2028, share: 33.1, lean: -18, points: 51.1, won_by: 'R'},
      {date: '2027-03-09', name: "California's 9th", cycle: 2028, left_out: 'no round with a Democrat and a Republican as the two leading candidates'}],
      coming: [{name: "Texas's 9th", date: '2027-05-01'}]};
    // the page's data is one line, "const DATA = {...};": the stand-in replaces whatever reading the page holds
    const at = html.indexOf('const DATA = '), end = html.indexOf(';\n', at); if (at < 0 || end < 0) fail('no data in the page');
    const data = JSON.parse(html.slice(at + 13, end)); if (!('specials_2028' in data)) fail('no reading of the specials in the page data');
    data.specials_2028 = stand;
    const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'sp-')), 'index.html');
    fs.writeFileSync(tmp, html.slice(0, at + 13) + JSON.stringify(data) + html.slice(end));
    const p = await (await b.newContext({viewport: {width: 1280, height: 900}})).newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
    await p.goto('file://' + tmp + '#research'); await p.waitForTimeout(900);
    const n = await p.evaluate(() => ({ text: document.getElementById('p-sp-now').textContent, rows: [...document.querySelectorAll('#sp-now tbody tr')].map(r => r.textContent), shown: !document.getElementById('sp-now-w').hidden }));
    if (!n.shown || n.rows.length !== 2 || !/51\.1%/.test(n.rows[0]) || !/Left out/.test(n.rows[1])) fail('the table of specials since 2026: ' + JSON.stringify(n.rows));
    if (!/the one special read points to 51\.1% for the Democrats, against 57\.2% in the 2026 House vote/.test(n.text) || !/A special for Texas.s 9th is set for May 1, 2027/.test(n.text) || errs.length) fail('the text: ' + n.text + ' ' + errs);
  } finally { await b.close(); }
  console.log('ok (special elections: ' + Q.cycles.length + ' elections and ' + Q.n + ' specials drawn, the wrong-side years in bold, the sentences from the record, the specials since 2026 from a reading)');
})();
