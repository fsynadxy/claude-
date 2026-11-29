#!/usr/bin/env node
// Render frames of scene/index.html with headless Chromium.
//   node tools/render.js stills OUT_DIR t1 t2 ...        -> PNG stills at given times
//   node tools/render.js video OUT.mp4 START_FRAME END_FRAME  -> encoded chunk (no audio)
const { chromium } = require('/opt/node-tools/node_modules/playwright');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const FPS = 30;

async function open() {
  const browser = await chromium.launch({ args: ['--allow-file-access-from-files', '--disable-web-security', '--force-color-profile=srgb'] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.error('[page]', m.text()); });
  page.on('pageerror', e => console.error('[pageerror]', e.message));
  await page.goto('file://' + path.resolve(__dirname, '../scene/index.html'));
  await page.evaluate(() => window.ready);
  return { browser, page };
}

async function grab(page, t, frame) {
  await page.evaluate(([t, f]) => window.renderFrame(t, f), [t, frame]);
  return page.screenshot({ type: 'png', clip: { x: 0, y: 0, width: 1920, height: 1080 }, animations: 'disabled', caret: 'initial' });
}

(async () => {
  const [mode, out, ...rest] = process.argv.slice(2);
  const { browser, page } = await open();
  if (mode === 'stills') {
    fs.mkdirSync(out, { recursive: true });
    for (const ts of rest) {
      const t = parseFloat(ts);
      const t0 = Date.now();
      const buf = await grab(page, t, Math.round(t * FPS));
      fs.writeFileSync(path.join(out, `t${t.toFixed(2).padStart(7, '0')}.png`), buf);
      console.log('still', t, (Date.now() - t0) + 'ms');
    }
  } else {
    const f0 = parseInt(rest[0]), f1 = parseInt(rest[1]);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '12', '-pix_fmt', 'yuv420p', '-tune', 'animation', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t0 = Date.now();
    for (let f = f0; f < f1; f++) {
      const buf = await grab(page, f / FPS, f);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if ((f - f0) % 60 === 0) console.log(`${path.basename(out)} frame ${f} (${((Date.now() - t0) / (f - f0 + 1)).toFixed(0)} ms/f)`);
    }
    ff.stdin.end();
    await new Promise(r => ff.on('close', r));
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
