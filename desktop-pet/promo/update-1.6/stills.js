// Renders the film at the given times to still_<t>.png (for checking), and reports page errors.
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2];
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const errs = [];
  page.on('pageerror', e => errs.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto('http://127.0.0.1:8765/update-1.6/clau-update-1.6.html?export');
  await page.evaluate(() => window.__promo.ready);
  for (const t of process.argv.slice(3).map(Number)) {
    await page.evaluate(t => window.__promo.render(t), t);
    await page.locator('#c').screenshot({ path: `${out}/still_${t}.png` });
  }
  console.log('errors:', JSON.stringify(errs));
  await b.close();
})();
