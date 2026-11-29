// props.js — the little bird, steam, water, petals, sparkles, notes
'use strict';

// ---------------------------------------------------------------- bird
// drawn facing left at origin = feet; s = body length in px
function drawBird(ctx, x, y, s, p = {}) {
  const facing = p.facing || -1;
  const tilt = p.tilt || 0, head = p.head || 0, peck = p.peck || 0;
  const squash = p.squash || 1, fluff = p.fluff || 0;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(s * (facing > 0 ? -1 : 1), s);
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  // legs
  if (!p.fly) {
    ctx.strokeStyle = '#9a7660'; ctx.lineWidth = 0.035;
    ctx.beginPath();
    ctx.moveTo(-0.06, -0.2 * squash); ctx.lineTo(-0.08, 0); ctx.moveTo(-0.08, 0); ctx.lineTo(-0.15, 0.005); ctx.moveTo(-0.08, 0); ctx.lineTo(-0.02, 0.01);
    ctx.moveTo(0.07, -0.2 * squash); ctx.lineTo(0.05, 0); ctx.moveTo(0.05, 0); ctx.lineTo(-0.02, 0.005); ctx.moveTo(0.05, 0); ctx.lineTo(0.11, 0.01);
    ctx.stroke();
  }
  ctx.translate(0, -0.4 * squash);
  ctx.rotate(tilt);
  ctx.scale(1 + fluff * 0.14, (1 + fluff * 0.12) * (2 - squash) * 0.5 + 0.5 * squash);
  const outline = 'rgba(90,60,45,0.55)';
  // tail
  ctx.fillStyle = '#7d5236';
  ctx.beginPath(); ctx.moveTo(0.2, -0.06); ctx.lineTo(0.66, -0.26 + (p.tail || 0)); ctx.lineTo(0.7, -0.15 + (p.tail || 0)); ctx.lineTo(0.24, 0.08); ctx.closePath(); ctx.fill();
  // far wing when flying
  if (p.fly) {
    const a = p.wing || 0;
    ctx.save(); ctx.translate(0.02, -0.1); ctx.rotate(-a * 0.8 - 0.3);
    ctx.fillStyle = '#7a4e32';
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(0.2, -0.5, 0.05, -0.62); ctx.quadraticCurveTo(-0.15, -0.4, -0.12, 0); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  // body
  ellipsePath(ctx, 0, 0, 0.36, 0.27); ctx.fillStyle = '#bf8a5e'; ctx.fill();
  ctx.save(); ellipsePath(ctx, 0, 0, 0.36, 0.27); ctx.clip();
  ellipsePath(ctx, -0.1, 0.13, 0.32, 0.2); ctx.fillStyle = '#f4e6cc'; ctx.fill();
  ctx.restore();
  ellipsePath(ctx, 0, 0, 0.36, 0.27); ctx.strokeStyle = outline; ctx.lineWidth = 0.02; ctx.stroke();
  // near wing
  if (p.fly) {
    const a = p.wing || 0;
    ctx.save(); ctx.translate(0.04, -0.06); ctx.rotate(a - 0.2);
    ctx.fillStyle = '#93603e';
    ctx.beginPath(); ctx.moveTo(-0.08, 0); ctx.quadraticCurveTo(0.25, -0.55, 0.12, -0.75); ctx.quadraticCurveTo(-0.2, -0.5, -0.2, 0.02); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = '#efd5ac'; ctx.lineWidth = 0.025;
    ctx.beginPath(); ctx.moveTo(-0.05, -0.15); ctx.lineTo(0.08, -0.5); ctx.moveTo(-0.12, -0.12); ctx.lineTo(-0.02, -0.5); ctx.stroke();
    ctx.restore();
  } else {
    ctx.save(); ctx.rotate(-0.22);
    ellipsePath(ctx, 0.1, -0.03, 0.25, 0.15); ctx.fillStyle = '#93603e'; ctx.fill();
    ctx.strokeStyle = '#efd5ac'; ctx.lineWidth = 0.03;
    ctx.beginPath(); ctx.arc(0.02, -0.2, 0.2, 0.9, 1.6); ctx.stroke();
    ctx.beginPath(); ctx.arc(0.12, -0.18, 0.2, 0.9, 1.6); ctx.stroke();
    ctx.strokeStyle = '#6e4529'; ctx.lineWidth = 0.025;
    ctx.beginPath(); ctx.moveTo(0.16, 0.02); ctx.lineTo(0.34, 0.06); ctx.stroke();
    ctx.restore();
  }
  // head (pivot at neck)
  ctx.save();
  ctx.translate(-0.2, -0.12);
  ctx.rotate(head + peck * 0.75);
  ctx.translate(-0.08, -0.1 + peck * 0.05);
  ctx.beginPath(); ctx.arc(0, 0, 0.2, 0, TAU); ctx.fillStyle = '#c99566'; ctx.fill();
  ctx.save(); ctx.beginPath(); ctx.arc(0, 0, 0.2, 0, TAU); ctx.clip();
  ctx.fillStyle = '#8f5a37'; ctx.fillRect(-0.3, -0.3, 0.6, 0.2);
  ellipsePath(ctx, -0.02, 0.06, 0.16, 0.11); ctx.fillStyle = '#fff6e6'; ctx.fill();
  ctx.restore();
  ctx.beginPath(); ctx.arc(0, 0, 0.2, 0, TAU); ctx.strokeStyle = outline; ctx.lineWidth = 0.02; ctx.stroke();
  // blush
  ellipsePath(ctx, -0.03, 0.08, 0.055, 0.03); ctx.fillStyle = 'rgba(245,150,140,0.55)'; ctx.fill();
  // eye
  if (p.blink || p.sleep) {
    ctx.strokeStyle = '#2b201c'; ctx.lineWidth = 0.025;
    ctx.beginPath(); ctx.arc(-0.09, -0.04, 0.04, 0.2, Math.PI - 0.2); ctx.stroke();
  } else {
    ctx.fillStyle = '#211814'; ctx.beginPath(); ctx.arc(-0.09, -0.03, 0.045, 0, TAU); ctx.fill();
    ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.arc(-0.105, -0.045, 0.016, 0, TAU); ctx.fill();
  }
  // beak
  const open = (p.chirp || 0) * 0.07;
  ctx.fillStyle = '#e2a55c';
  ctx.beginPath(); ctx.moveTo(-0.17, -0.05); ctx.lineTo(-0.31, -0.02 - open * 0.3); ctx.lineTo(-0.17, 0.01); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#cf8f48';
  ctx.beginPath(); ctx.moveTo(-0.17, 0.01); ctx.lineTo(-0.28, 0.0 + open); ctx.lineTo(-0.17, 0.05); ctx.closePath(); ctx.fill();
  ctx.restore();
  ctx.restore();
}

// hop between two points; returns {x,y,squash}
function hopPos(lt, t0, dur, ax, ay, bx, by, h) {
  const u = clamp((lt - t0) / dur);
  const x = lerp(ax, bx, u), y = lerp(ay, by, u) - Math.sin(u * Math.PI) * h;
  let squash = 1;
  if (lt < t0 && lt > t0 - 0.12) squash = 0.86; // crouch before jump
  else if (u > 0 && u < 1) squash = 1.1;
  else if (lt >= t0 + dur && lt < t0 + dur + 0.1) squash = 0.88;
  return { x, y, squash, airborne: u > 0 && u < 1 };
}

// ---------------------------------------------------------------- steam
function drawSteam(ctx, x, y, T, s = 1, a = 1, seed = 0) {
  ctx.save();
  const N = 26, P = 2.6;
  for (let i = 0; i < N; i++) {
    const t = ((T + i * P / N + seed) % P + P) % P;
    const u = t / P;
    const yy = y - u * 70 * s;
    const xx = x + (Math.sin(u * 5 + i * 1.7 + T * 0.9 + seed) * 6 + Math.sin(u * 2.3 + seed) * 8 * u) * s;
    const r = (2.5 + u * 11) * s;
    const al = a * 0.16 * Math.sin(Math.PI * Math.min(1, u * 1.15));
    if (al <= 0.003) continue;
    const g = ctx.createRadialGradient(xx, yy, 0, xx, yy, r);
    g.addColorStop(0, `rgba(255,255,255,${al})`); g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g; ctx.fillRect(xx - r, yy - r, r * 2, r * 2);
  }
  ctx.restore();
}

// ---------------------------------------------------------------- water from the can
function drawWaterStream(ctx, T, sx, sy, on0, on1, targetY, vx0 = -95, vy0 = -30) {
  const s = 1, rate = 70, g = 900;
  const first = Math.max(on0, T - 1.2);
  const n0 = Math.ceil(first * rate), n1 = Math.floor(Math.min(T, on1) * rate);
  ctx.save();
  ctx.lineCap = 'round';
  // continuous stream (thin, translucent)
  if (T > on0 && T < on1 + 0.1) {
    const amt = clamp((T - on0) / 0.25) * clamp((on1 + 0.1 - T) / 0.15);
    ctx.strokeStyle = `rgba(215,238,255,${0.5 * amt})`; ctx.lineWidth = 3.2 * s;
    ctx.beginPath(); ctx.moveTo(sx, sy);
    for (let k = 1; k <= 14; k++) {
      const tau = k * 0.018;
      const xx = sx + vx0 * tau + Math.sin(T * 30 + k) * 0.6 * s, yy = sy + vy0 * tau + 0.5 * g * tau * tau;
      if (yy > targetY) break;
      ctx.lineTo(xx, yy);
    }
    ctx.stroke();
  }
  for (let n = n0; n <= n1; n++) {
    const tb = n / rate;
    const tau = T - tb;
    const jitter = (hash1(n) - 0.5);
    const vx = vx0 * (1 + jitter * 0.25), vy = vy0 + jitter * 20 * s;
    let xx = sx + vx * tau, yy = sy + vy * tau + 0.5 * g * tau * tau;
    if (yy > targetY) {
      // splash: a tiny droplet bouncing up
      const tHit = (-vy + Math.sqrt(vy * vy + 2 * g * (targetY - sy))) / g;
      const ts = tau - tHit;
      if (ts > 0.35 || hash1(n * 3.1) > 0.45) continue;
      const bx = sx + vx * tHit + (hash1(n * 7.3) - 0.5) * 90 * s * ts * 2.5;
      const by = targetY - (60 * s * ts - 0.5 * g * ts * ts);
      if (by > targetY + 2) continue;
      ctx.fillStyle = `rgba(225,242,255,${0.8 * (1 - ts / 0.35)})`;
      ctx.beginPath(); ctx.arc(bx, by, 1.6 * s, 0, TAU); ctx.fill();
      continue;
    }
    const vyt = vy + g * tau;
    const ang = Math.atan2(vyt, vx);
    ctx.save(); ctx.translate(xx, yy); ctx.rotate(ang);
    ctx.fillStyle = 'rgba(205,232,252,0.85)'; ellipsePath(ctx, 0, 0, 4.2 * s, 1.8 * s); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,0.95)'; ellipsePath(ctx, -1 * s, -0.5 * s, 1.6 * s, 0.7 * s); ctx.fill();
    ctx.restore();
  }
  ctx.restore();
}

// ---------------------------------------------------------------- sparkles & notes
function drawSparkle(ctx, x, y, r, a, rot = 0, col = '255,250,230') {
  if (a <= 0.01) return;
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot);
  ctx.fillStyle = `rgba(${col},${a})`;
  ctx.beginPath();
  ctx.moveTo(0, -r); ctx.quadraticCurveTo(r * 0.12, -r * 0.12, r, 0); ctx.quadraticCurveTo(r * 0.12, r * 0.12, 0, r);
  ctx.quadraticCurveTo(-r * 0.12, r * 0.12, -r, 0); ctx.quadraticCurveTo(-r * 0.12, -r * 0.12, 0, -r); ctx.fill();
  const g = ctx.createRadialGradient(0, 0, 0, 0, 0, r * 0.7);
  g.addColorStop(0, `rgba(${col},${a * 0.6})`); g.addColorStop(1, `rgba(${col},0)`);
  ctx.fillStyle = g; ctx.fillRect(-r, -r, r * 2, r * 2);
  ctx.restore();
}
function sparkleBurst(ctx, x, y, lt, n, R, seed, col) {
  const r = rng(seed);
  for (let i = 0; i < n; i++) {
    const a0 = r() * TAU, d = R * (0.4 + 0.6 * r()), delay = r() * 0.35, life = 0.7 + r() * 0.5;
    const u = (lt - delay) / life;
    if (u < 0 || u > 1) continue;
    const e = Ease.out(u);
    drawSparkle(ctx, x + Math.cos(a0) * d * e, y + Math.sin(a0) * d * e - 10 * u, (3 + r() * 5) * (1 - u * 0.5), Math.sin(Math.PI * u), u * 2, col);
  }
}
function drawNote(ctx, x, y, s, a, col = '#e8855a') {
  if (a <= 0.01) return;
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.globalAlpha = a;
  ctx.fillStyle = col; ctx.strokeStyle = col; ctx.lineWidth = 1.6;
  ellipsePath(ctx, 0, 0, 4.2, 3, -0.4); ctx.fill();
  ctx.beginPath(); ctx.moveTo(3.6, -1); ctx.lineTo(3.6, -16); ctx.quadraticCurveTo(8, -12, 10, -8); ctx.stroke();
  ctx.restore();
}

// ---------------------------------------------------------------- screen-space particles
const PETALS = (() => {
  const r = rng(123), list = [];
  const cols = ['#f6a46d', '#f7c3ae', '#fff0de', '#f28d5a', '#fbd7b8'];
  for (let i = 0; i < 46; i++) list.push({
    x0: r() * 2400 - 200, y0: r() * 1300 - 200, vx: 30 + r() * 55, vy: 18 + r() * 28,
    ax: 30 + r() * 40, fx: 0.3 + r() * 0.5, ph: r() * TAU, spin: 1 + r() * 2.5, size: 5 + r() * 7,
    col: cols[Math.floor(r() * cols.length)], depth: 0.5 + r() * 1.2,
  });
  return list;
})();
function drawPetals(ctx, T, amount = 1, opts = {}) {
  if (amount <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const n = Math.floor(PETALS.length * amount);
  for (let i = 0; i < n; i++) {
    const p = PETALS[i];
    const k = (opts.scale || 1) * p.depth;
    let x = p.x0 + p.vx * T * k + p.ax * Math.sin(T * p.fx + p.ph);
    let y = p.y0 + p.vy * T * k + 20 * Math.sin(T * p.fx * 1.3 + p.ph * 2);
    x = ((x % 2400) + 2400) % 2400 - 240; y = ((y % 1400) + 1400) % 1400 - 160;
    const flip = Math.cos(T * p.spin + p.ph);
    ctx.save(); ctx.translate(x, y); ctx.rotate(T * p.spin * 0.4 + p.ph);
    ctx.scale(Math.max(0.15, Math.abs(flip)), 1);
    ctx.globalAlpha = (opts.alpha || 0.9) * (p.depth > 1.4 ? 0.75 : 1);
    ctx.fillStyle = p.col;
    const s = p.size * k * (opts.size || 1);
    ctx.beginPath(); ctx.moveTo(0, -s); ctx.quadraticCurveTo(s * 0.7, -s * 0.2, 0, s * 0.8); ctx.quadraticCurveTo(-s * 0.7, -s * 0.2, 0, -s); ctx.fill();
    ctx.restore();
  }
  ctx.globalAlpha = 1;
}
const BOKEH = (() => { const r = rng(91), l = []; for (let i = 0; i < 16; i++) l.push([r() * W, r() * H, 30 + r() * 70, r() * TAU, r()]); return l; })();
function drawBokeh(ctx, T, P, amount = 1) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save(); ctx.globalCompositeOperation = 'screen';
  for (const [x0, y0, R, ph, k] of BOKEH) {
    const x = x0 + 14 * Math.sin(T * 0.2 + ph), y = y0 + 10 * Math.cos(T * 0.17 + ph);
    const a = amount * (0.1 + 0.12 * Math.sin(T * 0.5 + ph) ** 2);
    const col = k < 0.5 ? P.glow : mixc(P.sun, [255, 255, 255], 0.3);
    const g = ctx.createRadialGradient(x, y, R * 0.7, x, y, R);
    g.addColorStop(0, rgba(col, a)); g.addColorStop(0.85, rgba(col, a * 0.8)); g.addColorStop(1, rgba(col, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, R, 0, TAU); ctx.fill();
  }
  ctx.restore();
}
const MOTES = (() => { const r = rng(55), l = []; for (let i = 0; i < 60; i++) l.push([r() * W, r() * H, r() * TAU, 0.6 + r() * 1.8, r()]); return l; })();
function drawMotes(ctx, T, P, amount = 1) {
  if (amount <= 0) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.save(); ctx.globalCompositeOperation = 'screen';
  for (const [x0, y0, ph, s, k] of MOTES) {
    const x = (x0 + 12 * T * (0.5 + k) + 30 * Math.sin(T * 0.3 + ph)) % W;
    const y = (y0 - 8 * T * (0.3 + k) + 20 * Math.sin(T * 0.4 + ph * 2) + H * 10) % H;
    const a = amount * (0.25 + 0.35 * Math.sin(T * 1.3 + ph * 3) ** 2) * (0.4 + 0.6 * (x / W));
    const g = ctx.createRadialGradient(x, y, 0, x, y, s * 3);
    g.addColorStop(0, rgba(mixc(P.sun, [255, 255, 255], 0.4), a)); g.addColorStop(1, rgba(P.sun, 0));
    ctx.fillStyle = g; ctx.fillRect(x - s * 3, y - s * 3, s * 6, s * 6);
  }
  ctx.restore();
}
