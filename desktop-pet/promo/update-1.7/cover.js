// node cover.js <out.png> [4:3]: the film's cover, drawn by film.html (needs serve_utf8.py running)
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(), page = await b.newPage({ viewport: { width: 1920, height: 1080 } }), errs = []; page.on('pageerror', e => errs.push(String(e)));
  await page.goto('http://127.0.0.1:8766/update-1.7/film.html?export'); await page.waitForFunction(() => window.__ready, null, { timeout: 60000 });
  const d = await page.evaluate((r) => { r === '4:3' ? window.__promo.cover43() : window.__promo.cover(); return document.getElementById('c').toDataURL('image/png'); }, process.argv[3]); require('fs').writeFileSync(process.argv[2], Buffer.from(d.split(',')[1], 'base64')); console.log('errors', JSON.stringify(errs)); await b.close();
})();
