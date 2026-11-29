// main.js — frame renderer: shot selection, dissolves, grade, titles
'use strict';
let MAIN, BUF_A, BUF_B, GRAIN;

function screenOf(cam, wx, wy, p) {
  const z = 1 + (cam.z - 1) * p;
  const cx = REF.x + (cam.x - REF.x) * p, cy = REF.y + (cam.y - REF.y) * p;
  return [W / 2 + (wx - cx) * z, H / 2 + (wy - cy) * z];
}

function grade(ctx, info, T) {
  const { P, cam } = info;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save();
  // ambient colour of the hour
  ctx.globalCompositeOperation = 'multiply';
  ctx.fillStyle = rgb(P.ambient); ctx.fillRect(0, 0, W, H);
  // warm wash from the sun side
  let [sx, sy] = sunPos(P.tod); sy += info.sunDy || 0;
  const [ssx, ssy] = screenOf(cam, sx, sy, info.sunDy ? 0.35 : 0.5);
  ctx.globalCompositeOperation = 'screen';
  const g = ctx.createRadialGradient(ssx, ssy, 0, ssx, ssy, 1500);
  const a = 0.09 + P.lightA * 0.42;
  g.addColorStop(0, rgba(P.glow, a)); g.addColorStop(0.5, rgba(P.glow, a * 0.3)); g.addColorStop(1, rgba(P.glow, 0));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  // god rays
  ctx.globalAlpha = 0.5 + 0.5 * smooth(P.tod);
  for (let i = 0; i < 6; i++) {
    const ang = Math.PI * 0.62 + i * 0.09 + 0.02 * Math.sin(T * 0.2 + i);
    const L = 2600, w = 0.02 + 0.012 * Math.sin(i * 2.3);
    const rg = ctx.createLinearGradient(ssx, ssy, ssx + Math.cos(ang) * L, ssy + Math.sin(ang) * L);
    rg.addColorStop(0, rgba(P.sun, 0.08)); rg.addColorStop(1, rgba(P.sun, 0));
    ctx.fillStyle = rg;
    ctx.beginPath(); ctx.moveTo(ssx, ssy);
    ctx.lineTo(ssx + Math.cos(ang - w) * L, ssy + Math.sin(ang - w) * L);
    ctx.lineTo(ssx + Math.cos(ang + w) * L, ssy + Math.sin(ang + w) * L); ctx.closePath(); ctx.fill();
  }
  ctx.globalAlpha = 1;
  // keep some contrast once the light turns golden
  const k = 0.1 + 0.22 * smooth((P.tod - 0.3) / 0.6);
  ctx.globalCompositeOperation = 'overlay'; ctx.globalAlpha = k;
  ctx.drawImage(ctx.canvas, 0, 0);
  ctx.globalAlpha = 1;
  // gentle warm tint
  ctx.globalCompositeOperation = 'soft-light';
  ctx.fillStyle = rgba(P.warm, P.warmA + 0.05); ctx.fillRect(0, 0, W, H);
  // vignette
  ctx.globalCompositeOperation = 'source-over';
  const v = ctx.createRadialGradient(W / 2, H * 0.48, H * 0.45, W / 2, H * 0.5, H * 1.05);
  v.addColorStop(0, 'rgba(40,25,45,0)'); v.addColorStop(1, `rgba(40,25,45,${0.26 + 0.12 * smooth(P.tod - 0.4)})`);
  ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
  ctx.restore();
}

function grain(ctx, frame) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save();
  ctx.globalCompositeOperation = 'overlay';
  ctx.globalAlpha = 0.07;
  const r = rng(frame * 7 + 1);
  const ox = Math.floor(r() * 256), oy = Math.floor(r() * 256);
  ctx.fillStyle = ctx.createPattern(GRAIN, 'repeat');
  ctx.translate(-ox, -oy);
  ctx.fillRect(ox, oy, W, H);
  ctx.restore();
}

function textFx(ctx, txt, x, y, font, a, opts = {}) {
  if (a <= 0.003) return;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.font = font; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  if (opts.spacing) ctx.letterSpacing = opts.spacing;
  ctx.globalAlpha = a;
  ctx.shadowColor = opts.shadow || 'rgba(70,60,110,0.35)'; ctx.shadowBlur = opts.blur == null ? 18 : opts.blur;
  ctx.fillStyle = opts.color || '#fffaf2';
  ctx.fillText(txt, x, y + (opts.rise || 0));
  ctx.restore();
}

function overlays(ctx, info, T) {
  if (info.title != null) {
    const lt = info.title;
    const a = smooth((lt - 2.0) / 1.3) * (1 - smooth((lt - 7.3) / 1.2));
    textFx(ctx, '阳台午后', W / 2, 360, '400 118px "LXGW WenKai"', a, { spacing: '22px', rise: (1 - smooth((lt - 2.0) / 1.6)) * 14 });
    const b = smooth((lt - 2.8) / 1.3) * (1 - smooth((lt - 7.1) / 1.2));
    textFx(ctx, '—  a balcony afternoon  —', W / 2, 462, 'italic 500 40px "Cormorant Garamond"', b, { spacing: '4px' });
  }
  if (info.ending != null) {
    const lt = info.ending;
    const a = smooth((lt - 7.6) / 1.6) * (1 - smooth((lt - 11.4) / 1.0));
    textFx(ctx, '阳台午后', W / 2, 452, '400 84px "LXGW WenKai"', a, { spacing: '18px' });
    textFx(ctx, 'fin.', W / 2, 545, 'italic 500 46px "Cormorant Garamond"', a, { spacing: '6px' });
  }
}

function credits(ctx, T) {
  const lt = T - 128.7;
  if (lt < 0) return;
  const a = smooth(lt / 0.9) * (1 - smooth((lt - 3.7) / 0.7));
  const lines = [
    ['配乐', 'Balcony Afternoon (Instrumental)'],
    ['角色', '原创立绘  ·  表情与动作差分 Nano Banana 2.1'],
    ['场景', 'Canvas 代码绘制'],
  ];
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.textBaseline = 'middle';
  ctx.font = '400 44px "LXGW WenKai"';
  const vw = Math.max(...lines.map(([, v]) => ctx.measureText(v).width));
  const gap = 36, kw = 92, x0 = W / 2 - (kw + gap + vw) / 2;
  lines.forEach(([k, v], i) => {
    const y = 430 + i * 92;
    ctx.globalAlpha = a * 0.75; ctx.fillStyle = '#f0b48c'; ctx.font = '400 40px "LXGW WenKai"'; ctx.textAlign = 'right';
    ctx.fillText(k, x0 + kw, y);
    ctx.globalAlpha = a; ctx.fillStyle = '#fff6ea'; ctx.font = '400 44px "LXGW WenKai"'; ctx.textAlign = 'left';
    ctx.fillText(v, x0 + kw + gap, y);
  });
  ctx.restore();
}

function renderShotInto(ctx, shot, T) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none';
  ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
  performanceTime = T;
  const info = shot.draw(ctx, T, T - shot.t0);
  // screen-space particles
  drawPetals(ctx, T, info.petals || 0, { size: info.petalSize || 1 });
  drawMotes(ctx, T, info.P, info.motes || 0);
  grade(ctx, info, T);
  overlays(ctx, info, T);
  return info;
}

function renderFrame(T, frame = Math.round(T * FPS)) {
  const ctx = MAIN.getContext('2d');
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.filter = 'none'; ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
  if (T >= 128.6) { credits(ctx, T); grain(ctx, frame); return; }
  let idx = SHOTS.findIndex(s => T >= s.t0 && T < s.t1);
  if (idx < 0) idx = SHOTS.length - 1;
  const cur = SHOTS[idx], next = SHOTS[idx + 1];
  let blend = null;
  if (next && next.xin && T > next.t0 - next.xin / 2) blend = [cur, next, (T - (next.t0 - next.xin / 2)) / next.xin];
  else if (cur.xin && T < cur.t0 + cur.xin / 2 && idx > 0) blend = [SHOTS[idx - 1], cur, (T - (cur.t0 - cur.xin / 2)) / cur.xin];
  if (blend) {
    const [a, b, u] = blend;
    renderShotInto(BUF_A.getContext('2d'), a, T);
    renderShotInto(BUF_B.getContext('2d'), b, T);
    ctx.drawImage(BUF_A, 0, 0);
    ctx.globalAlpha = Ease.sine(u);
    ctx.drawImage(BUF_B, 0, 0);
    ctx.globalAlpha = 1;
  } else {
    renderShotInto(ctx, cur, T);
  }
  // fades
  const fadeIn = 1 - smooth(T / 1.6);
  const fadeOut = smooth((T - 126.4) / 2.0);
  const f = Math.max(fadeIn, fadeOut);
  if (f > 0) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(0,0,0,${f})`; ctx.fillRect(0, 0, W, H); }
  grain(ctx, frame);
}

async function init() {
  MAIN = document.getElementById('c');
  BUF_A = makeCanvas(W, H); BUF_B = makeCanvas(W, H); LAYER = makeCanvas(W, H);
  GRAIN = makeCanvas(256, 256);
  const g = GRAIN.getContext('2d'), id = g.createImageData(256, 256), r = rng(4242);
  for (let i = 0; i < id.data.length; i += 4) { const v = 128 + (r() - 0.5) * 255 * 0.9; id.data[i] = id.data[i + 1] = id.data[i + 2] = v; id.data[i + 3] = 255; }
  g.putImageData(id, 0, 0);
  await Promise.all([
    document.fonts.load('400 80px "LXGW WenKai"', '阳台午后完配乐角色场景原创立绘表情与动作差分代码绘制·Balcony Afternoon (Instrumental) Nano Banana 2.1 Canvas'),
    document.fonts.load('italic 500 40px "Cormorant Garamond"', 'a balcony afternoon fin.'),
  ]);
  await loadSprites('../assets/sprites');
  buildPanoramas();
  buildCloudField('A', 3, 18, { x0: -1100, x1: 3100, y0: -1150, y1: 440, wMin: 230, wMax: 640, pMin: 0.32, pMax: 0.5, seedW: 8 });
  buildCloudField('B', 4, 13, { x0: -900, x1: 2900, y0: -380, y1: 360, wMin: 260, wMax: 700, pMin: 0.28, pMax: 0.4, seedW: 9 });
  window.renderFrame = renderFrame;
  return true;
}
window.ready = init();
