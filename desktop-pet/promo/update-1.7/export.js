// node export.js <out.mp4> [workers]: renders the film in parallel pieces, then joins them with audio/mix.wav (needs serve_utf8.py running)
const { chromium } = require('playwright'), { spawn, execFileSync } = require('child_process'), fs = require('fs'), os = require('os'), path = require('path');
(async () => {
  const out = process.argv[2], K = Number(process.argv[3] || 3), fps = 30, tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'update17-'));
  const b = await chromium.launch(), n = Math.round(JSON.parse(fs.readFileSync('timeline.json')).duration * fps), errs = [];
  await Promise.all(Array.from({ length: K }, async (_, k) => {
    const page = await b.newPage({ viewport: { width: 1920, height: 1080 } }); page.on('pageerror', e => errs.push(String(e)));
    await page.goto('http://127.0.0.1:8766/update-1.7/film.html?export'); await page.waitForFunction(() => window.__ready, null, { timeout: 90000 });
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p', '-crf', '19', '-preset', 'fast', '-r', String(fps), `${tmp}/${k}.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = Math.round(n * k / K); i < Math.round(n * (k + 1) / K); i++) {
      const d = await page.evaluate(t => { window.__promo.render(t); return document.getElementById('c').toDataURL('image/jpeg', 0.94); }, i / fps);
      if (!ff.stdin.write(Buffer.from(d.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r)); console.log('piece', k, 'done');
  }));
  await b.close(); fs.writeFileSync(`${tmp}/list.txt`, Array.from({ length: K }, (_, k) => `file '${tmp}/${k}.mp4'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', `${tmp}/list.txt`, '-i', 'audio/mix.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out]);
  fs.rmSync(tmp, { recursive: true }); console.log('frames', n, 'errors', JSON.stringify(errs));
})();
