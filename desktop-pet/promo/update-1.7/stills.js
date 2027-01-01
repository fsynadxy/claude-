// node stills.js <out dir> <seconds ...>: pictures of the film at those times, for checking (needs serve_utf8.py running)
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2], b = await chromium.launch(), page = await b.newPage({ viewport: { width: 1920, height: 1080 } }), errs = [];
  page.on('pageerror', e => errs.push(String(e))); page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto('http://127.0.0.1:8766/update-1.7/film.html?export'); await page.waitForFunction(() => window.__ready, null, { timeout: 60000 }).catch(() => errs.push('not ready'));
  for (const t of process.argv.slice(3).map(Number)) { const d = await page.evaluate(t => { window.__promo.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.9); }, t).catch(e => { errs.push(String(e)); return null; }); if (d) require('fs').writeFileSync(`${out}/s_${t}.jpg`, Buffer.from(d.split(',')[1], 'base64')); }
  console.log('errors:', JSON.stringify(errs)); await b.close();
})();
