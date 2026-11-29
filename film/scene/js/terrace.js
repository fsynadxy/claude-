// terrace.js — the rooftop terrace set (front view): attic hut, railing, deck, plants, table
'use strict';

const TA = {
  horizon: 520, floorY: 820, railTop: 596, capY: 746, wallX1: 472, eaveY: 215,
  door: { x0: 140, x1: 400, top: 312, rodY: 456, bottom: 818 },
  chime: { x: 528, y: 219 },
  table: { x: 1310, top: 702, base: 948, rx: 150, ry: 27 },
  sit: { x: 1636, y: 985, s: 0.222, ax: 700, ay: 2428 },
  stand: { x: 900, y: 985, s: 0.256 },
  plantStand: { x0: 612, x1: 792, top: 733, low: 800, floor: 842 },
};

// ---------- sun-projected shadows ----------
function shadowTip(bx, by, h, tod) {
  const [sx, sy0] = sunPos(tod);
  const sy = Math.min(sy0, TA.horizon - 12);
  const px = bx, py = by - h;
  // line1: S + a (P - S) ; line2: V + b (B - V) with V = (sx, horizon)
  const d1x = px - sx, d1y = py - sy, d2x = bx - sx, d2y = by - TA.horizon;
  const den = d1x * d2y - d1y * d2x;
  if (Math.abs(den) < 1e-6) return [bx, by + h * 0.2];
  const a = ((sx - sx) * d2y - (TA.horizon - sy) * d2x) / den;
  let tx = sx + a * d1x, ty = sy + a * d1y;
  // limit extreme lengths near sunset
  const maxL = h * 3.2;
  const L = Math.hypot(tx - bx, ty - by);
  if (L > maxL || ty < by) { const k = maxL / Math.max(L, 1e-3); tx = bx + (tx - bx) * k; ty = by + Math.abs(ty - by) * k; }
  return [tx, ty];
}

// ---------- deck ----------
function drawDeck(ctx, cam, P) {
  camTransform(ctx, cam, 1);
  const y0 = TA.floorY;
  const g = ctx.createLinearGradient(0, y0, 0, 1300);
  g.addColorStop(0, '#f0dcbc'); g.addColorStop(0.5, '#e6cca6'); g.addColorStop(1, '#d9b98f');
  ctx.fillStyle = g; ctx.fillRect(-1200, y0, 4600, 900);
  // boards converge to the vanishing point
  const vx = 960, vy = TA.horizon;
  ctx.strokeStyle = 'rgba(176,138,98,0.55)'; ctx.lineWidth = 1.3;
  ctx.beginPath();
  for (let x = -3000; x <= 5000; x += 54) {
    const k = (1500 - vy) / (y0 - vy);
    ctx.moveTo(x, y0); ctx.lineTo(vx + (x - vx) * k, 1500);
  }
  ctx.stroke();
  // board end seams
  const r = rng(31);
  ctx.strokeStyle = 'rgba(176,138,98,0.45)'; ctx.lineWidth = 1.2;
  ctx.beginPath();
  for (let i = 0; i < 90; i++) {
    const bi = Math.floor(r() * 150) - 55;
    const yy = y0 + 6 + Math.pow(r(), 1.3) * 300;
    const k = (yy - vy) / (y0 - vy);
    const xa = vx + (bi * 54 - 3000 % 54 - vx) * k, xb = vx + ((bi + 1) * 54 - 3000 % 54 - vx) * k;
    ctx.moveTo(xa, yy); ctx.lineTo(xb, yy);
  }
  ctx.stroke();
  // contact darkness at the parapet foot
  const ao = ctx.createLinearGradient(0, y0, 0, y0 + 40);
  ao.addColorStop(0, 'rgba(120,90,80,0.35)'); ao.addColorStop(1, 'rgba(120,90,80,0)');
  ctx.fillStyle = ao; ctx.fillRect(-1200, y0, 4600, 40);
  // rug under the table
  const rx = 1430, ry = 958;
  ellipsePath(ctx, rx, ry, 270, 50); ctx.fillStyle = '#f3e7d6'; ctx.fill();
  ellipsePath(ctx, rx, ry, 270, 50); ctx.lineWidth = 9; ctx.strokeStyle = '#e8946a'; ctx.stroke();
  ellipsePath(ctx, rx, ry, 248, 43); ctx.lineWidth = 2.5; ctx.strokeStyle = '#d9b48f'; ctx.stroke();
  ctx.save(); ctx.setLineDash([6, 9]); ellipsePath(ctx, rx, ry, 226, 37); ctx.lineWidth = 3; ctx.strokeStyle = '#eaa77e'; ctx.stroke(); ctx.restore();
}

// railing / hut / object shadows on the deck (multiply)
function drawDeckShadows(ctx, cam, P, casters) {
  camTransform(ctx, cam, 1);
  const tod = P.tod;
  ctx.save();
  ctx.beginPath(); ctx.rect(-1200, TA.floorY, 4600, 900); ctx.clip();
  ctx.globalCompositeOperation = 'multiply';
  const sh = rgba(mixc(P.shadow, [255, 255, 255], 0.25), 1);
  ctx.globalAlpha = lerp(0.34, 0.5, smooth(tod));
  ctx.fillStyle = sh;
  // parapet (height 74) + balusters + top rail
  const fy = TA.floorY;
  const hCap = fy - TA.capY, hTop = fy - TA.railTop;
  ctx.beginPath();
  const xs = [];
  for (let x = 480; x <= 2700; x += 40) xs.push(x);
  ctx.moveTo(480, fy);
  for (const x of xs) { const [tx, ty] = shadowTip(x, fy, hCap, tod); ctx.lineTo(tx, ty); }
  ctx.lineTo(2700, fy); ctx.closePath(); ctx.fill();
  ctx.beginPath();
  for (let x = 494; x <= 2700; x += 34) {
    const [ax, ay] = shadowTip(x, fy, hCap, tod), [bx, by] = shadowTip(x + 10, fy, hCap, tod);
    const [cx2, cy2] = shadowTip(x + 10, fy, hTop - 14, tod), [dx, dy] = shadowTip(x, fy, hTop - 14, tod);
    ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.lineTo(cx2, cy2); ctx.lineTo(dx, dy); ctx.closePath();
  }
  ctx.fill();
  ctx.beginPath();
  let first = true;
  for (let x = 480; x <= 2700; x += 40) { const [tx, ty] = shadowTip(x, fy, hTop - 16, tod); if (first) { ctx.moveTo(tx, ty); first = false; } else ctx.lineTo(tx, ty); }
  for (let x = 2700; x >= 480; x -= 40) { const [tx, ty] = shadowTip(x, fy, hTop + 2, tod); ctx.lineTo(tx, ty); }
  ctx.closePath(); ctx.fill();
  // hut
  ctx.beginPath();
  const [h1x, h1y] = shadowTip(TA.wallX1, fy, fy - 160, tod), [h2x, h2y] = shadowTip(-900, fy, fy - 160, tod);
  ctx.moveTo(-900, fy); ctx.lineTo(TA.wallX1, fy); ctx.lineTo(h1x, h1y); ctx.lineTo(h2x, h2y); ctx.closePath(); ctx.fill();
  // casters: {kind:'ellipse', x, y, rx, h} or {kind:'sprite', ...}
  for (const c of casters) {
    if (c.kind === 'blob') {
      const [tx, ty] = shadowTip(c.x, c.y, c.h, tod);
      ctx.save();
      ctx.globalAlpha *= c.a || 1;
      ctx.beginPath();
      ctx.moveTo(c.x - c.rx, c.y);
      ctx.quadraticCurveTo(lerp(c.x - c.rx, tx, 0.5) - c.rx * 0.3, lerp(c.y, ty, 0.5), tx, ty);
      ctx.quadraticCurveTo(lerp(c.x + c.rx, tx, 0.5) + c.rx * 0.3, lerp(c.y, ty, 0.5), c.x + c.rx, c.y);
      ctx.closePath(); ctx.fill();
      ctx.restore();
    } else if (c.kind === 'sprite') {
      drawSpriteShadow(ctx, cam, c, tod);
    }
  }
  ctx.restore();
  // contact shadows (soft, under objects)
  camTransform(ctx, cam, 1);
  for (const c of casters) {
    const cx = c.x, cy = c.y + 2, rx = (c.crx || c.rx || 40), ry = rx * 0.2;
    const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, rx);
    g.addColorStop(0, 'rgba(90,65,80,0.5)'); g.addColorStop(0.55, 'rgba(90,65,80,0.22)'); g.addColorStop(1, 'rgba(90,65,80,0)');
    ctx.save(); ctx.translate(cx, cy); ctx.scale(1, ry / rx); ctx.translate(-cx, -cy);
    ctx.fillStyle = g; ctx.fillRect(cx - rx, cy - rx, rx * 2, rx * 2); ctx.restore();
  }
}

// ---------- railing ----------
function drawRailing(ctx, cam, P, x0 = 472, x1 = 2800) {
  camTransform(ctx, cam, 1);
  const fy = TA.floorY;
  // parapet
  const g = ctx.createLinearGradient(0, TA.capY, 0, fy);
  g.addColorStop(0, '#efe3d3'); g.addColorStop(1, '#e2d3c0');
  ctx.fillStyle = g; ctx.fillRect(x0, TA.capY + 8, x1 - x0, fy - TA.capY - 8);
  ctx.fillStyle = 'rgba(170,140,120,0.25)'; ctx.fillRect(x0, TA.capY + 8, x1 - x0, 5);
  ctx.fillStyle = '#faf4ea'; ctx.fillRect(x0 - 4, TA.capY, x1 - x0 + 8, 10);
  ctx.fillStyle = '#ffffff'; ctx.fillRect(x0 - 4, TA.capY, x1 - x0 + 8, 2);
  // balusters
  for (let x = x0 + 22; x <= x1; x += 34) {
    ctx.fillStyle = '#f6f1e9'; ctx.fillRect(x, TA.railTop + 16, 10, TA.capY - TA.railTop - 16);
    ctx.fillStyle = '#ddd3c6'; ctx.fillRect(x + 6, TA.railTop + 16, 4, TA.capY - TA.railTop - 16);
    // small collar detail
    ctx.fillStyle = '#e9e1d6'; ctx.fillRect(x - 1.5, TA.railTop + 70, 13, 6);
    ctx.fillStyle = '#e9e1d6'; ctx.fillRect(x - 1.5, TA.capY - 12, 13, 6);
  }
  // top rail
  const tg = ctx.createLinearGradient(0, TA.railTop, 0, TA.railTop + 18);
  tg.addColorStop(0, '#fffdf8'); tg.addColorStop(0.6, '#f3ece2'); tg.addColorStop(1, '#d9cfc1');
  ctx.fillStyle = tg; ctx.fillRect(x0 - 6, TA.railTop, x1 - x0 + 12, 18);
  // rim light along the top (backlit)
  ctx.fillStyle = rgba(mixc(P.glow, [255, 255, 255], 0.5), 0.5 + 0.4 * smooth(P.tod));
  ctx.fillRect(x0 - 6, TA.railTop - 1, x1 - x0 + 12, 2);
}

// a wooden planter box hanging on the railing, trailing flowers
function drawRailPlanter(ctx, cam, P, T, x, w) {
  camTransform(ctx, cam, 1);
  const y = TA.railTop + 4;
  const wd = wind(T);
  // trailing vines
  const r = rng(Math.floor(x));
  for (let i = 0; i < 9; i++) {
    const vx = x + 10 + r() * (w - 20), len = 40 + r() * 60;
    const sw = Math.sin(swayPhase(T, 0.35, i) ) * 6 * wd;
    ctx.strokeStyle = '#6f9a5e'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(vx, y + 40); ctx.quadraticCurveTo(vx + sw * 0.5, y + 40 + len * 0.5, vx + sw, y + 40 + len); ctx.stroke();
    for (let k = 0; k < 4; k++) {
      const u = (k + 1) / 5;
      const lx = vx + sw * u * u, ly = y + 40 + len * u;
      ctx.fillStyle = k % 2 ? '#7fb36b' : '#8fc27a';
      ellipsePath(ctx, lx + (k % 2 ? 4 : -4), ly, 6, 3.5, k % 2 ? 0.5 : -0.5); ctx.fill();
    }
  }
  // box
  ctx.fillStyle = '#b98a62'; ctx.fillRect(x, y, w, 44);
  ctx.fillStyle = '#a77753'; ctx.fillRect(x, y + 14, w, 2); ctx.fillRect(x, y + 29, w, 2);
  ctx.fillStyle = '#cf9f74'; ctx.fillRect(x - 3, y - 2, w + 6, 6);
  // flowers on top
  for (let i = 0; i < 14; i++) {
    const fx = x + 8 + r() * (w - 16), fy = y - 6 - r() * 26;
    const sw = Math.sin(swayPhase(T, 0.4, i + 3)) * 2.5 * wd;
    ctx.fillStyle = '#76a965'; ellipsePath(ctx, fx + sw * 0.5, fy + 12, 9, 5, r() - 0.5); ctx.fill();
    const col = r() < 0.55 ? '#f08a4f' : (r() < 0.5 ? '#fbf3e4' : '#f6b57a');
    drawDaisy(ctx, fx + sw, fy, 6 + r() * 3, col, '#f6c84c', 8);
  }
}

function drawDaisy(ctx, x, y, R, petal, center, n = 10, rot = 0) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot);
  ctx.fillStyle = petal;
  for (let i = 0; i < n; i++) {
    ctx.rotate(TAU / n);
    ellipsePath(ctx, R * 0.55, 0, R * 0.55, R * 0.22); ctx.fill();
  }
  ctx.fillStyle = center; ctx.beginPath(); ctx.arc(0, 0, R * 0.32, 0, TAU); ctx.fill();
  ctx.restore();
}

// ---------- attic hut ----------
function drawHut(ctx, cam, P, T, opts = {}) {
  camTransform(ctx, cam, 1);
  const fy = TA.floorY, X1 = TA.wallX1, EY = TA.eaveY;
  // wall
  const g = ctx.createLinearGradient(0, EY, 0, fy);
  g.addColorStop(0, '#e9d9c3'); g.addColorStop(0.25, '#f2e5d2'); g.addColorStop(1, '#ecdcc6');
  ctx.fillStyle = g; ctx.fillRect(-1200, EY, X1 + 1200, fy - EY);
  // plaster blotches
  const r = rng(44);
  for (let i = 0; i < 40; i++) {
    ctx.fillStyle = `rgba(${r() < 0.5 ? '200,175,150' : '255,250,240'},${0.06 + r() * 0.06})`;
    ellipsePath(ctx, -400 + r() * 860, EY + 60 + r() * 560, 20 + r() * 50, 8 + r() * 20); ctx.fill();
  }
  // corner pilaster
  ctx.fillStyle = '#f7eee1'; ctx.fillRect(X1 - 20, EY, 20, fy - EY);
  ctx.fillStyle = 'rgba(160,130,110,0.25)'; ctx.fillRect(X1 - 22, EY, 2, fy - EY);
  ctx.fillStyle = rgba(mixc(P.glow, [255, 255, 255], 0.4), 0.55); ctx.fillRect(X1 - 2, EY, 2, fy - EY);
  // baseboard
  ctx.fillStyle = '#d9c8b1'; ctx.fillRect(-1200, fy - 22, X1 + 1200, 22);
  ctx.fillStyle = '#e8dac6'; ctx.fillRect(-1200, fy - 22, X1 + 1200, 3);

  drawDoor(ctx, P, T, opts);
  drawWallShelf(ctx, P, T);
  drawLamp(ctx, P, T);
  drawIvy(ctx, P, T);

  // shadow under the eave
  const sg = ctx.createLinearGradient(0, EY, 0, EY + 110);
  sg.addColorStop(0, 'rgba(120,90,80,0.32)'); sg.addColorStop(1, 'rgba(120,90,80,0)');
  ctx.fillStyle = sg; ctx.fillRect(-1200, EY, X1 + 1200, 110);
  drawEave(ctx, P);
  drawHangingPlant(ctx, P, T, 70);
}

function drawEave(ctx, P) {
  const EY = TA.eaveY, x0 = -1200, x1 = 548;
  // roof slope (seen slightly from below: show 3 tile rows)
  const rows = [[EY - 88, '#bf6a4b'], [EY - 60, '#c97452'], [EY - 32, '#d07d58']];
  ctx.fillStyle = '#a95c41'; ctx.fillRect(x0, EY - 100, x1 - x0, 100);
  for (const [y, col] of rows) {
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.moveTo(x0, y);
    for (let x = x0; x < x1; x += 28) { ctx.lineTo(x, y); ctx.arc(x + 14, y + 22, 14, Math.PI, 0, true); }
    ctx.lineTo(x1, y); ctx.lineTo(x1, y - 30); ctx.lineTo(x0, y - 30); ctx.closePath(); ctx.fill();
    ctx.fillStyle = 'rgba(255,220,190,0.25)';
    for (let x = x0; x < x1; x += 28) ctx.fillRect(x + 4, y - 26, 3, 24);
  }
  // fascia board + gutter
  ctx.fillStyle = '#f6efe4'; ctx.fillRect(x0, EY - 8, x1 - x0, 12);
  ctx.fillStyle = '#d8cdbf'; ctx.fillRect(x0, EY + 2, x1 - x0, 3);
  ctx.fillStyle = '#9c5238'; ctx.fillRect(x1 - 4, EY - 104, 6, 112);
  // backlit rim on the roof edge
  ctx.fillStyle = rgba(mixc(P.glow, [255, 255, 255], 0.3), 0.55);
  ctx.fillRect(x0, EY - 101, x1 - x0, 2.5);
}

function doorPath(ctx, d, inset = 0) {
  const r = (d.x1 - d.x0) / 2 - inset, cx = (d.x0 + d.x1) / 2;
  ctx.beginPath();
  ctx.moveTo(d.x0 + inset, d.bottom);
  ctx.lineTo(d.x0 + inset, d.top + r + inset);
  ctx.arc(cx, d.top + r + inset, r, Math.PI, 0);
  ctx.lineTo(d.x1 - inset, d.bottom);
  ctx.closePath();
}

function drawDoor(ctx, P, T, opts) {
  const d = TA.door, cx = (d.x0 + d.x1) / 2;
  // frame
  doorPath(ctx, d, -16); ctx.fillStyle = '#fbf7ef'; ctx.fill();
  doorPath(ctx, d, -16); ctx.lineWidth = 2; ctx.strokeStyle = 'rgba(150,120,100,0.35)'; ctx.stroke();
  // interior
  ctx.save();
  doorPath(ctx, d, 0); ctx.clip();
  const ig = ctx.createLinearGradient(0, d.top, 0, d.bottom);
  ig.addColorStop(0, '#6b4c40'); ig.addColorStop(1, '#3d2c28');
  ctx.fillStyle = ig; ctx.fillRect(d.x0, d.top, d.x1 - d.x0, d.bottom - d.top);
  // bookshelf silhouette and warm lamp inside
  ctx.fillStyle = '#4a3530'; ctx.fillRect(d.x0 + 150, d.rodY + 10, 70, 260);
  const bcol = ['#8c5f4b', '#6f6a84', '#9b7a4e', '#a5684f', '#5e7a72'];
  for (let s = 0; s < 3; s++) for (let i = 0; i < 6; i++) {
    ctx.fillStyle = bcol[(i + s) % 5]; ctx.fillRect(d.x0 + 154 + i * 10, d.rodY + 30 + s * 70, 8, 40 + ((i * 7 + s) % 3) * 6);
  }
  const lg = ctx.createRadialGradient(d.x0 + 60, d.rodY + 40, 0, d.x0 + 60, d.rodY + 40, 160);
  lg.addColorStop(0, 'rgba(255,200,130,0.45)'); lg.addColorStop(1, 'rgba(255,200,130,0)');
  ctx.fillStyle = lg; ctx.fillRect(d.x0, d.top, 300, 400);
  // opened door leaf (inward) at the right
  ctx.fillStyle = '#9b6a4a';
  ctx.beginPath(); ctx.moveTo(d.x1 - 4, d.rodY - 10); ctx.lineTo(d.x1 - 46, d.rodY + 8); ctx.lineTo(d.x1 - 46, d.bottom - 10); ctx.lineTo(d.x1 - 4, d.bottom); ctx.closePath(); ctx.fill();
  ctx.fillStyle = 'rgba(180,210,225,0.55)';
  ctx.beginPath(); ctx.moveTo(d.x1 - 12, d.rodY + 10); ctx.lineTo(d.x1 - 38, d.rodY + 22); ctx.lineTo(d.x1 - 38, d.rodY + 150); ctx.lineTo(d.x1 - 12, d.rodY + 145); ctx.closePath(); ctx.fill();
  // transom glass in the arch
  ctx.beginPath(); ctx.rect(d.x0, d.top, d.x1 - d.x0, d.rodY - 14 - d.top); ctx.clip();
  const tg = ctx.createLinearGradient(0, d.top, 0, d.rodY);
  tg.addColorStop(0, rgba(mixc(P.skyMid, [255, 255, 255], 0.35), 1)); tg.addColorStop(1, rgba(mixc(P.skyLow, [255, 255, 255], 0.3), 1));
  ctx.fillStyle = tg; ctx.fillRect(d.x0, d.top, d.x1 - d.x0, d.rodY - d.top);
  ctx.strokeStyle = '#fbf7ef'; ctx.lineWidth = 6;
  ctx.beginPath();
  for (let i = 1; i < 4; i++) { const a = Math.PI + i * Math.PI / 4; ctx.moveTo(cx, d.rodY - 14); ctx.lineTo(cx + Math.cos(a) * 200, d.rodY - 14 + Math.sin(a) * 200); }
  ctx.stroke();
  ctx.fillStyle = 'rgba(255,255,255,0.35)';
  ctx.beginPath(); ctx.moveTo(d.x0 + 30, d.rodY - 20); ctx.lineTo(d.x0 + 70, d.top + 40); ctx.lineTo(d.x0 + 85, d.top + 50); ctx.lineTo(d.x0 + 45, d.rodY - 20); ctx.fill();
  ctx.restore();
  // transom bar
  ctx.fillStyle = '#fbf7ef'; ctx.fillRect(d.x0 - 2, d.rodY - 16, d.x1 - d.x0 + 4, 10);
  // step
  ctx.fillStyle = '#e4d8c7'; ctx.fillRect(d.x0 - 22, d.bottom - 2, d.x1 - d.x0 + 44, 16);
  ctx.fillStyle = '#f3ebdf'; ctx.fillRect(d.x0 - 22, d.bottom - 2, d.x1 - d.x0 + 44, 3);
  if (!opts.curtainLater) drawCurtain(ctx, P, T, opts.curtainOpen || 0);
}

// sheer curtain: two panels; open in [0,1] gathers them to the sides
function drawCurtain(ctx, P, T, open = 0) {
  const d = TA.door, top = d.rodY - 4, bot = d.bottom - 6;
  const wd = wind(T);
  const midX = (d.x0 + d.x1) / 2;
  ctx.save();
  doorPath(ctx, d, 0); ctx.clip();
  for (const side of [-1, 1]) {
    const xOut = side < 0 ? d.x0 + 2 : d.x1 - 2;
    const xIn = lerp(midX + side * 2, xOut - side * 34, open);
    const pts = [];
    const N = 14;
    for (let i = 0; i <= N; i++) {
      const u = i / N; // 0 top -> 1 bottom
      const billow = (Math.sin(swayPhase(T, 0.45, side + 3)) * 0.5 + 0.5) * wd;
      const dx = (u * u) * (18 + 40 * billow) * (1 - open * 0.7) + Math.sin(T * 1.7 + u * 5 + side) * 4 * u * wd;
      pts.push([xIn + dx * (side < 0 ? 1 : 0.6), top + u * (bot - top)]);
    }
    ctx.beginPath();
    ctx.moveTo(xOut, top);
    for (const [x, y] of pts) ctx.lineTo(x, y);
    // bottom hem flutters
    const hemY = bot + Math.sin(T * 2.3 + side) * 3 * wd;
    ctx.lineTo(xOut + side * 0, hemY);
    ctx.closePath();
    const cg = ctx.createLinearGradient(xOut, 0, pts[N][0], 0);
    cg.addColorStop(0, 'rgba(255,253,248,0.9)'); cg.addColorStop(1, 'rgba(255,252,246,0.72)');
    ctx.fillStyle = cg; ctx.fill();
    // folds
    ctx.save(); ctx.clip();
    const folds = 6;
    for (let f = 0; f < folds; f++) {
      const u = (f + 0.5) / folds;
      ctx.strokeStyle = f % 2 ? 'rgba(210,200,195,0.35)' : 'rgba(255,255,255,0.6)';
      ctx.lineWidth = 7;
      ctx.beginPath();
      for (let i = 0; i <= N; i++) {
        const v = i / N;
        const xx = lerp(xOut, pts[i][0], u) + Math.sin(T * 1.3 + f + v * 3) * 2 * v;
        if (i === 0) ctx.moveTo(xx, top); else ctx.lineTo(xx, pts[i][1]);
      }
      ctx.stroke();
    }
    ctx.restore();
  }
  ctx.restore();
  // rod
  ctx.fillStyle = '#c9a27a'; ctx.fillRect(d.x0 - 6, top - 6, d.x1 - d.x0 + 12, 6);
}

function drawWallShelf(ctx, P, T) {
  const x = 6, y = 650, w = 118;
  ctx.fillStyle = '#b98a62'; ctx.fillRect(x, y, w, 9);
  ctx.fillStyle = '#9d7150'; ctx.fillRect(x + 12, y + 9, 5, 18); ctx.fillRect(x + w - 17, y + 9, 5, 18);
  const wd = wind(T);
  for (let i = 0; i < 3; i++) {
    const px = x + 22 + i * 37;
    // herbs
    for (let k = 0; k < 7; k++) {
      const a = -Math.PI / 2 + (k - 3) * 0.28 + Math.sin(swayPhase(T, 0.5, i * 7 + k)) * 0.05 * wd;
      const L = 20 + (k * 13 % 9);
      ctx.strokeStyle = '#6c9b5c'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(px, y - 16); ctx.lineTo(px + Math.cos(a) * L, y - 16 + Math.sin(a) * L); ctx.stroke();
      ctx.fillStyle = k % 2 ? '#86bb72' : '#9ccb83';
      ellipsePath(ctx, px + Math.cos(a) * L, y - 16 + Math.sin(a) * L, 5, 3, a); ctx.fill();
    }
    ctx.fillStyle = '#d48a62';
    ctx.beginPath(); ctx.moveTo(px - 13, y - 20); ctx.lineTo(px + 13, y - 20); ctx.lineTo(px + 10, y); ctx.lineTo(px - 10, y); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#e09a72'; ctx.fillRect(px - 14, y - 22, 28, 5);
  }
}

function drawLamp(ctx, P, T) {
  const x = 428, y = 470;
  const night = clamp((P.tod - 0.9) / 0.3);
  const iron = '#6b5650';
  ctx.strokeStyle = iron; ctx.lineWidth = 3; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.moveTo(x + 2, y - 36); ctx.quadraticCurveTo(x + 18, y - 38, x + 18, y - 26); ctx.stroke();
  ctx.fillStyle = iron; ctx.fillRect(x - 2, y - 42, 6, 14);
  ctx.fillStyle = rgb(mixc(hex('#fbf1dc'), hex('#ffd890'), night));
  ctx.beginPath(); ctx.moveTo(x + 9, y - 18); ctx.lineTo(x + 27, y - 18); ctx.lineTo(x + 25, y + 8); ctx.lineTo(x + 11, y + 8); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = iron; ctx.lineWidth = 2; ctx.stroke();
  ctx.fillStyle = iron; ctx.beginPath(); ctx.moveTo(x + 6, y - 18); ctx.quadraticCurveTo(x + 18, y - 30, x + 30, y - 18); ctx.closePath(); ctx.fill();
  ctx.fillRect(x + 9, y + 7, 18, 4);
  if (night > 0) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    const g = ctx.createRadialGradient(x + 16, y, 0, x + 16, y, 120);
    g.addColorStop(0, `rgba(255,200,120,${0.55 * night})`); g.addColorStop(1, 'rgba(255,200,120,0)');
    ctx.fillStyle = g; ctx.fillRect(x - 110, y - 120, 250, 240); ctx.restore();
  }
}

function drawIvy(ctx, P, T) {
  const r = rng(12);
  const wd = wind(T);
  const leaves = [];
  ctx.strokeStyle = '#6d8f58'; ctx.lineWidth = 2.2;
  ctx.beginPath();
  let x = TA.wallX1 - 10, y = TA.floorY - 20;
  ctx.moveTo(x, y);
  for (let i = 0; i < 34; i++) {
    const nx = TA.wallX1 - 12 + Math.sin(i * 0.7) * 9, ny = y - 13;
    ctx.lineTo(nx, ny); x = nx; y = ny;
    if (r() < 0.85) leaves.push([x, y, r() < 0.5 ? -1 : 1, 0.7 + r() * 0.5]);
  }
  ctx.stroke();
  for (const [lx, ly, s, k] of leaves) {
    const a = s * 0.9 + Math.sin(swayPhase(T, 0.6, lx + ly)) * 0.12 * wd;
    drawHeartLeaf(ctx, lx + s * 6, ly, 9 * k, a, s > 0 ? '#7fae68' : '#6c9c5b');
  }
}
function drawHeartLeaf(ctx, x, y, s, a, col) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(a);
  ctx.fillStyle = col;
  ctx.beginPath(); ctx.moveTo(0, 0);
  ctx.bezierCurveTo(-s * 0.9, -s * 0.5, -s * 0.7, -s * 1.3, 0, -s * 0.95);
  ctx.bezierCurveTo(s * 0.7, -s * 1.3, s * 0.9, -s * 0.5, 0, 0);
  ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.25)'; ctx.lineWidth = 0.8;
  ctx.beginPath(); ctx.moveTo(0, -s * 0.1); ctx.lineTo(0, -s * 0.85); ctx.stroke();
  ctx.restore();
}

function drawHangingPlant(ctx, P, T, x) {
  const top = TA.eaveY + 4, L = 120;
  const ang = Math.sin(swayPhase(T, 0.28, 21)) * 0.03 * (0.5 + wind(T));
  ctx.save(); ctx.translate(x, top); ctx.rotate(ang);
  ctx.strokeStyle = '#a58a6c'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(-22, L); ctx.moveTo(0, 0); ctx.lineTo(22, L); ctx.moveTo(0, 0); ctx.lineTo(0, L + 2); ctx.stroke();
  // trailing pothos
  const r = rng(5);
  for (let v = 0; v < 6; v++) {
    const vx = -24 + v * 10, len = 60 + r() * 110;
    const sw = Math.sin(swayPhase(T, 0.4, v + 30)) * 5 * wind(T);
    ctx.strokeStyle = '#6f965c'; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(vx, L + 10); ctx.quadraticCurveTo(vx + sw * 0.4, L + 10 + len * 0.5, vx + sw, L + 10 + len); ctx.stroke();
    for (let k = 1; k <= 5; k++) {
      const u = k / 5.5;
      drawHeartLeaf(ctx, vx + sw * u * u + (k % 2 ? 5 : -5), L + 10 + len * u + 6, 8, k % 2 ? 2.6 : -2.6, k % 2 ? '#88bb70' : '#73a862');
    }
  }
  ctx.fillStyle = '#f5efe6';
  ctx.beginPath(); ctx.moveTo(-28, L); ctx.lineTo(28, L); ctx.quadraticCurveTo(26, L + 34, 0, L + 36); ctx.quadraticCurveTo(-26, L + 34, -28, L); ctx.fill();
  ctx.fillStyle = '#e28c62'; ctx.fillRect(-28, L + 6, 56, 4);
  ctx.restore();
}

// ---------- wind chime (furin) ----------
function chimeAngles(T) {
  const wd = wind(T);
  const a = (0.1 + 0.22 * wd) * Math.sin(T * 2.3 + 0.8 * noise1(T * 0.4, 9)) + 0.04 * noise1(T * 1.3, 4);
  const b = (0.25 + 0.4 * wd) * Math.sin(T * 2.3 - 0.9 + 0.8 * noise1(T * 0.4, 9)) + 0.12 * noise1(T * 1.6, 5);
  return [a, b];
}
function drawChime(ctx, cam, P, T, scale = 1) {
  camTransform(ctx, cam, 1);
  const { x, y } = TA.chime;
  const [a, b] = chimeAngles(T);
  ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale);
  ctx.strokeStyle = '#7b6a5f'; ctx.lineWidth = 1.2;
  ctx.rotate(a);
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 52); ctx.stroke();
  ctx.translate(0, 52);
  // bell (glass dome)
  const R = 21;
  ctx.beginPath(); ctx.arc(0, R, R, Math.PI, 0); ctx.lineTo(R, R + 3); ctx.lineTo(-R, R + 3); ctx.closePath();
  const gg = ctx.createLinearGradient(-R, 0, R, R);
  gg.addColorStop(0, 'rgba(236,248,255,0.82)'); gg.addColorStop(1, 'rgba(205,228,240,0.7)');
  ctx.fillStyle = gg; ctx.fill();
  ctx.save(); ctx.clip();
  // painted goldfish & waves
  ctx.fillStyle = '#ee7a45';
  ellipsePath(ctx, -7, R - 2, 6, 3.6, -0.3); ctx.fill();
  ctx.beginPath(); ctx.moveTo(-1.5, R - 4); ctx.lineTo(4, R - 8); ctx.lineTo(4, R + 1); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#f39a5c'; ellipsePath(ctx, 9, R - 9, 4, 2.5, 0.4); ctx.fill();
  ctx.strokeStyle = '#6fa6d6'; ctx.lineWidth = 1.3;
  ctx.beginPath(); for (let i = -R; i < R; i += 7) { ctx.moveTo(i, R + 1); ctx.quadraticCurveTo(i + 3.5, R - 3, i + 7, R + 1); } ctx.stroke();
  ctx.restore();
  ctx.strokeStyle = 'rgba(255,255,255,0.95)'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(0, R, R - 5, Math.PI * 1.15, Math.PI * 1.45); ctx.stroke();
  ctx.fillStyle = '#e4774a'; ctx.fillRect(-R, R + 1, R * 2, 2.5);
  ctx.strokeStyle = 'rgba(120,140,160,0.5)'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.arc(0, R, R, Math.PI, 0); ctx.stroke();
  // clapper + strip (swings with its own angle)
  ctx.translate(0, 6);
  ctx.rotate(b - a);
  ctx.strokeStyle = '#7b6a5f'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 54); ctx.stroke();
  ctx.fillStyle = '#c0d6e2'; ctx.beginPath(); ctx.arc(0, R + 6, 3, 0, TAU); ctx.fill();
  ctx.translate(0, 54);
  const flutter = Math.sin(T * 5.2) * 0.08 * wind(T);
  ctx.rotate(flutter);
  ctx.fillStyle = '#fff8ea';
  ctx.beginPath(); ctx.moveTo(-9, 0); ctx.lineTo(9, 0); ctx.lineTo(9 + flutter * 20, 66); ctx.lineTo(-9 + flutter * 20, 66); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#ef8c5a'; ctx.fillRect(-9, 0, 18, 5);
  ctx.strokeStyle = 'rgba(200,120,90,0.7)'; ctx.lineWidth = 1.4;
  // a tiny flower painted on the strip
  drawDaisy(ctx, flutter * 10, 30, 6, '#f08a4f', '#f6d56a', 8);
  ctx.restore();
}

// ---------- plants ----------
function drawMonstera(ctx, cam, P, T, x, yb) {
  camTransform(ctx, cam, 1);
  const wd = wind(T);
  const leaves = [[-1.95, 185, 1.0], [-1.5, 215, 1.1], [-1.2, 190, 1.0], [-2.4, 150, 0.85], [-1.05, 140, 0.85], [-1.75, 120, 0.8]];
  for (let i = 0; i < leaves.length; i++) {
    let [a, L, k] = leaves[i];
    a += Math.sin(swayPhase(T, 0.33, i * 3)) * 0.035 * (0.4 + wd);
    const ex = x + Math.cos(a) * L, ey = yb - 92 + Math.sin(a) * L;
    ctx.strokeStyle = '#5f8c4e'; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(x, yb - 92); ctx.quadraticCurveTo(x + Math.cos(a) * L * 0.5, yb - 92 + Math.sin(a) * L * 0.6 - 20, ex, ey); ctx.stroke();
    drawMonsteraLeaf(ctx, ex, ey, 62 * k, a + 0.25 * Math.sign(Math.cos(a)) + 0.0, i);
  }
  // pot
  ctx.fillStyle = '#f4efe7';
  ctx.beginPath(); ctx.moveTo(x - 46, yb - 98); ctx.lineTo(x + 46, yb - 98); ctx.lineTo(x + 36, yb); ctx.lineTo(x - 36, yb); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#e1d8cc'; ctx.beginPath(); ctx.moveTo(x + 16, yb - 98); ctx.lineTo(x + 46, yb - 98); ctx.lineTo(x + 36, yb); ctx.lineTo(x + 10, yb); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#f9f5ef'; ctx.fillRect(x - 49, yb - 104, 98, 10);
  ctx.fillStyle = '#e78f63'; ctx.fillRect(x - 44, yb - 70, 86, 5);
}
const LEAF_CACHE = {};
function monsteraLeafCanvas(seed) {
  const key = seed % 2;
  if (LEAF_CACHE[key]) return LEAF_CACHE[key];
  const S = 200, c = makeCanvas(S * 2 + 20, S * 2.6), g = c.getContext('2d');
  g.translate(S + 10, S * 2.2);
  paintMonsteraLeaf(g, S, key);
  return (LEAF_CACHE[key] = c);
}
function drawMonsteraLeaf(ctx, x, y, s, a, seed) {
  const c = monsteraLeafCanvas(seed), S = 200, k = s / S;
  ctx.save(); ctx.translate(x, y); ctx.rotate(a + Math.PI / 2); ctx.scale(k, k);
  ctx.drawImage(c, -(S + 10), -S * 2.2);
  ctx.restore();
}
function paintMonsteraLeaf(ctx, s, seed) {
  ctx.save();
  ctx.fillStyle = seed % 2 ? '#6faa5e' : '#62a057';
  ctx.beginPath();
  ctx.moveTo(0, s * 0.15);
  ctx.bezierCurveTo(-s * 0.95, s * 0.05, -s * 0.85, -s * 1.15, 0, -s * 1.05);
  ctx.bezierCurveTo(s * 0.85, -s * 1.15, s * 0.95, s * 0.05, 0, s * 0.15);
  ctx.fill();
  // splits
  ctx.strokeStyle = 'rgba(30,40,30,0)';
  ctx.save(); ctx.globalCompositeOperation = 'destination-out';
  ctx.lineWidth = s * 0.07; ctx.lineCap = 'round'; ctx.strokeStyle = '#000';
  for (let i = 0; i < 4; i++) {
    const v = -0.15 - i * 0.22;
    ctx.beginPath(); ctx.moveTo(-s * 0.95, s * v - s * 0.05); ctx.lineTo(-s * 0.42, s * v + s * 0.02);
    ctx.moveTo(s * 0.95, s * v - s * 0.05); ctx.lineTo(s * 0.42, s * v + s * 0.02); ctx.stroke();
  }
  ctx.restore();
  ctx.strokeStyle = 'rgba(220,240,200,0.55)'; ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.moveTo(0, s * 0.12); ctx.quadraticCurveTo(s * 0.05, -s * 0.5, 0, -s * 0.98); ctx.stroke();
  ctx.fillStyle = 'rgba(255,255,255,0.12)';
  ctx.beginPath(); ctx.moveTo(0, s * 0.1); ctx.bezierCurveTo(s * 0.8, 0, s * 0.8, -s * 1.1, 0, -s * 1.02); ctx.fill();
  ctx.restore();
}

// gerbera flower; open 0 (bud) .. 1 (open)
function drawGerbera(ctx, x, y, R, open, rot = 0, tilt = 0.85) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot);
  if (open < 0.02) {
    // closed bud
    ctx.fillStyle = '#7fb069';
    ctx.beginPath(); ctx.moveTo(0, R * 0.3); ctx.bezierCurveTo(-R * 0.45, R * 0.1, -R * 0.35, -R * 0.55, 0, -R * 0.7); ctx.bezierCurveTo(R * 0.35, -R * 0.55, R * 0.45, R * 0.1, 0, R * 0.3); ctx.fill();
    ctx.fillStyle = '#f08a4f';
    ctx.beginPath(); ctx.moveTo(-R * 0.18, -R * 0.4); ctx.quadraticCurveTo(0, -R * 0.95, R * 0.18, -R * 0.4); ctx.closePath(); ctx.fill();
    ctx.restore(); return;
  }
  const o = open;
  ctx.scale(1, lerp(1, tilt, o));
  // sepals
  ctx.fillStyle = '#76a862';
  for (let i = 0; i < 8; i++) { ctx.save(); ctx.rotate(i * TAU / 8 + 0.2); ellipsePath(ctx, 0, R * 0.25 * o, R * 0.12, R * 0.3 * o); ctx.fill(); ctx.restore(); }
  const layers = [[18, 1.0, '#ef7f45', '#f6a36b'], [16, 0.78, '#f48c50', '#fbb47c'], [14, 0.55, '#f79a5c', '#ffc792']];
  for (const [n, k, c1, c2] of layers) {
    for (let i = 0; i < n; i++) {
      const ang = i * TAU / n + k * 0.7;
      // closed petals point up; open ones radiate
      const spread = lerp(0.18, 1, Ease.out(o));
      const aa = lerp(-Math.PI / 2 + (ang - Math.PI) * 0.12, ang, spread);
      const len = R * k * lerp(0.55, 1, o);
      ctx.save(); ctx.rotate(aa);
      const g = ctx.createLinearGradient(0, 0, len, 0);
      g.addColorStop(0, c2); g.addColorStop(1, c1);
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.moveTo(R * 0.1, -R * 0.05);
      ctx.quadraticCurveTo(len * 0.6, -R * 0.13, len, -R * 0.02);
      ctx.quadraticCurveTo(len * 1.02, R * 0.02, len, R * 0.04);
      ctx.quadraticCurveTo(len * 0.6, R * 0.13, R * 0.1, R * 0.05); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
  }
  // centre disk
  ctx.fillStyle = '#c4562d'; ctx.beginPath(); ctx.arc(0, 0, R * 0.26 * lerp(0.6, 1, o), 0, TAU); ctx.fill();
  ctx.fillStyle = '#f7d58a'; ctx.beginPath(); ctx.arc(0, 0, R * 0.17 * lerp(0.6, 1, o), 0, TAU); ctx.fill();
  ctx.fillStyle = '#fff4d6'; ctx.beginPath(); ctx.arc(-R * 0.05, -R * 0.05, R * 0.07, 0, TAU); ctx.fill();
  ctx.restore();
}

// gerbera pot on the plant stand. bloom = opening of the bud (0..1)
const GERB = {
  pot: { x: 706, y: TA.plantStand.top },
  flowers: [
    { bx: 692, by: 690, x: 664, y: 618, R: 21, rot: -0.25 },
    { bx: 718, by: 690, x: 748, y: 610, R: 22, rot: 0.3 },
  ],
  bud: { bx: 705, by: 690, x: 708, y: 586, R: 24 },
};
function drawPlantStand(ctx, cam, P, T, bloom = 0, opts = {}) {
  camTransform(ctx, cam, 1);
  const s = TA.plantStand;
  const wd = wind(T);
  // legs & boards
  ctx.fillStyle = '#a97b55';
  ctx.fillRect(s.x0 + 6, s.top, 8, s.floor - s.top); ctx.fillRect(s.x1 - 14, s.top, 8, s.floor - s.top);
  ctx.fillStyle = '#c4946a'; ctx.fillRect(s.x0, s.top, s.x1 - s.x0, 10); ctx.fillRect(s.x0 + 4, s.low, s.x1 - s.x0 - 8, 9);
  ctx.fillStyle = '#d6a97e'; ctx.fillRect(s.x0, s.top, s.x1 - s.x0, 2.5);
  // lower herb pots
  for (const [px, col] of [[652, '#8fbf75'], [752, '#9ccc80']]) {
    ctx.fillStyle = '#6f9e5d'; ctx.beginPath(); ctx.arc(px - 7, s.low - 30, 14, 0, TAU); ctx.arc(px + 7, s.low - 28, 13, 0, TAU); ctx.arc(px, s.low - 40, 13, 0, TAU); ctx.fill();
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(px - 6, s.low - 33, 11, 0, TAU); ctx.arc(px + 5, s.low - 42, 10, 0, TAU); ctx.fill();
    ctx.fillStyle = '#d68b61'; ctx.beginPath(); ctx.moveTo(px - 17, s.low - 24); ctx.lineTo(px + 17, s.low - 24); ctx.lineTo(px + 13, s.low); ctx.lineTo(px - 13, s.low); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#e39d74'; ctx.fillRect(px - 18, s.low - 26, 36, 5);
  }
  // succulent pot
  {
    const px = 640, py = s.top;
    ctx.fillStyle = '#f6f2ea'; ctx.beginPath(); ctx.moveTo(px - 17, py - 26); ctx.lineTo(px + 17, py - 26); ctx.lineTo(px + 13, py); ctx.lineTo(px - 13, py); ctx.closePath(); ctx.fill();
    for (let i = 0; i < 9; i++) {
      const a = -Math.PI / 2 + (i - 4) * 0.33;
      ctx.fillStyle = i % 2 ? '#93bfa1' : '#a9cfb0';
      ellipsePath(ctx, px + Math.cos(a) * 9, py - 30 + Math.sin(a) * 9, 9, 4.5, a); ctx.fill();
    }
    ctx.fillStyle = '#bfe0c2'; ctx.beginPath(); ctx.arc(px, py - 33, 5, 0, TAU); ctx.fill();
  }
  // gerbera: leaves, stems, flowers, bud
  const pot = GERB.pot;
  for (let i = 0; i < 7; i++) {
    const a = -Math.PI / 2 + (i - 3) * 0.42 + Math.sin(swayPhase(T, 0.5, i + 40)) * 0.04 * wd;
    ctx.save(); ctx.translate(pot.x + (i - 3) * 4, pot.y - 40); ctx.rotate(a + Math.PI / 2);
    ctx.fillStyle = i % 2 ? '#6ea25c' : '#7cb267';
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.bezierCurveTo(-13, -12, -9, -38, 0, -46); ctx.bezierCurveTo(9, -38, 13, -12, 0, 0); ctx.fill();
    ctx.strokeStyle = 'rgba(230,250,210,0.5)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, -2); ctx.lineTo(0, -42); ctx.stroke();
    ctx.restore();
  }
  const sway = k => Math.sin(swayPhase(T, 0.42, k)) * 3 * (0.3 + wd);
  const all = [...GERB.flowers.map((f, i) => ({ ...f, o: 1, k: i })), { ...GERB.bud, rot: 0.02, o: bloom, k: 9 }];
  for (const f of all) {
    const sx = sway(f.k);
    ctx.strokeStyle = '#679a55'; ctx.lineWidth = 3.2;
    ctx.beginPath(); ctx.moveTo(f.bx, f.by); ctx.quadraticCurveTo(lerp(f.bx, f.x, 0.3), lerp(f.by, f.y, 0.6), f.x + sx, f.y + 6); ctx.stroke();
  }
  // pot (in front of stems' base)
  ctx.fillStyle = '#d4825a';
  ctx.beginPath(); ctx.moveTo(pot.x - 34, pot.y - 44); ctx.lineTo(pot.x + 34, pot.y - 44); ctx.lineTo(pot.x + 26, pot.y); ctx.lineTo(pot.x - 26, pot.y); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#bf6f4b'; ctx.beginPath(); ctx.moveTo(pot.x + 10, pot.y - 44); ctx.lineTo(pot.x + 34, pot.y - 44); ctx.lineTo(pot.x + 26, pot.y); ctx.lineTo(pot.x + 6, pot.y); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#e3936a'; ctx.fillRect(pot.x - 37, pot.y - 52, 74, 11);
  ctx.fillStyle = '#efad86'; ctx.fillRect(pot.x - 37, pot.y - 52, 74, 2.5);
  if (opts.wetPot) { ctx.fillStyle = `rgba(120,60,40,${0.25 * opts.wetPot})`; ctx.fillRect(pot.x - 30, pot.y - 41, 60, 38); }
  for (const f of all) {
    const sx = sway(f.k);
    drawGerbera(ctx, f.x + sx, f.y, f.R, f.o, f.rot + sx * 0.01);
  }
}

// ---------- table & tableware ----------
function drawTable(ctx, cam, P, T, items = {}) {
  camTransform(ctx, cam, 1);
  const t = TA.table;
  // pedestal (wrought iron, cream)
  ctx.fillStyle = '#efe7dc';
  ctx.fillRect(t.x - 7, t.top + 40, 14, t.base - t.top - 52);
  ctx.fillStyle = '#d9cfc2'; ctx.fillRect(t.x + 2, t.top + 40, 5, t.base - t.top - 52);
  ctx.strokeStyle = '#efe7dc'; ctx.lineWidth = 7; ctx.lineCap = 'round';
  ctx.beginPath();
  for (const s of [-1, 1]) { ctx.moveTo(t.x, t.base - 22); ctx.quadraticCurveTo(t.x + s * 30, t.base - 10, t.x + s * 62, t.base - 2); }
  ctx.moveTo(t.x, t.base - 22); ctx.quadraticCurveTo(t.x + 6, t.base - 8, t.x + 10, t.base + 6);
  ctx.stroke();
  // tablecloth drape with lace hem
  const drop = 58;
  ctx.fillStyle = '#fdfaf4';
  ctx.beginPath();
  ctx.ellipse(t.x, t.top, t.rx, t.ry, 0, Math.PI, 0, true);
  const hem = u => [t.x + t.rx + 2 - u * (t.rx * 2 + 4), t.top + drop * 0.6 + Math.sin(u * Math.PI) * t.ry * 0.95 + 2.5 * Math.sin(u * 40)];
  ctx.lineTo(...hem(0));
  for (let i = 0; i <= 48; i++) ctx.lineTo(...hem(i / 48));
  ctx.closePath(); ctx.fill();
  // fold shading
  ctx.save(); ctx.clip();
  for (let i = 0; i < 9; i++) {
    const xx = t.x - t.rx + 18 + i * 34;
    const g = ctx.createLinearGradient(xx - 10, 0, xx + 10, 0);
    g.addColorStop(0, 'rgba(200,185,175,0)'); g.addColorStop(0.5, 'rgba(200,185,175,0.35)'); g.addColorStop(1, 'rgba(200,185,175,0)');
    ctx.fillStyle = g; ctx.fillRect(xx - 10, t.top, 20, drop + 40);
  }
  ctx.restore();
  // lace scallops
  ctx.fillStyle = '#fffdf9';
  for (let i = 0; i <= 20; i++) {
    const [xx, yy] = hem(i / 20);
    ctx.beginPath(); ctx.arc(xx, yy - 1, 7.5, 0, Math.PI); ctx.fill();
    ctx.strokeStyle = 'rgba(200,180,170,0.5)'; ctx.lineWidth = 0.8; ctx.stroke();
  }
  ctx.strokeStyle = 'rgba(220,150,110,0.55)'; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.ellipse(t.x, t.top + drop * 0.42, t.rx * 1.005, t.ry, 0, 0.1, Math.PI - 0.1); ctx.stroke();
  // top surface
  ellipsePath(ctx, t.x, t.top, t.rx, t.ry); ctx.fillStyle = '#fffcf7'; ctx.fill();
  ellipsePath(ctx, t.x, t.top, t.rx * 0.8, t.ry * 0.75); ctx.strokeStyle = 'rgba(230,170,130,0.35)'; ctx.lineWidth = 1.5; ctx.stroke();
  // items, back to front
  if (items.vase !== false) drawBudVase(ctx, T, t.x - 20, t.top - 8);
  if (items.teapot !== false) drawTeapot(ctx, t.x - 78, t.top + 2);
  if (items.cookies !== false) drawCookiePlate(ctx, t.x + 40, t.top + 8, items.cookies);
  if (items.cup) drawCupSaucer(ctx, t.x + 100, t.top + 4, 1);
}

function drawTeapot(ctx, x, y) {
  ctx.save(); ctx.translate(x, y);
  // shadow on cloth
  ellipsePath(ctx, 4, 0, 44, 7); ctx.fillStyle = 'rgba(150,120,110,0.18)'; ctx.fill();
  // spout (left)
  ctx.fillStyle = '#f7f3ec';
  ctx.beginPath(); ctx.moveTo(-26, -20); ctx.quadraticCurveTo(-46, -22, -58, -46); ctx.lineTo(-52, -48); ctx.quadraticCurveTo(-40, -30, -22, -34); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = 'rgba(150,130,120,0.6)'; ctx.lineWidth = 1.2; ctx.stroke();
  // handle (right)
  ctx.strokeStyle = '#f2ece3'; ctx.lineWidth = 7;
  ctx.beginPath(); ctx.moveTo(26, -42); ctx.bezierCurveTo(56, -48, 54, -10, 28, -14); ctx.stroke();
  ctx.strokeStyle = 'rgba(150,130,120,0.5)'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(26, -46); ctx.bezierCurveTo(61, -52, 59, -6, 28, -10); ctx.stroke();
  // body
  const g = ctx.createRadialGradient(-10, -40, 4, 0, -28, 44);
  g.addColorStop(0, '#ffffff'); g.addColorStop(0.7, '#f4efe7'); g.addColorStop(1, '#ddd3c7');
  ctx.fillStyle = g;
  ellipsePath(ctx, 0, -28, 36, 28); ctx.fill();
  ctx.strokeStyle = 'rgba(150,130,120,0.6)'; ctx.lineWidth = 1.2; ctx.stroke();
  // painted flower
  drawDaisy(ctx, 6, -26, 11, '#f08a4f', '#f7d36a', 12);
  ctx.fillStyle = '#7fb069'; ellipsePath(ctx, -8, -18, 6, 2.5, -0.5); ctx.fill(); ellipsePath(ctx, 18, -18, 6, 2.5, 0.5); ctx.fill();
  // gold rims
  ctx.strokeStyle = '#d9b26a'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.ellipse(0, -50, 22, 5, 0, 0, Math.PI); ctx.stroke();
  // lid
  ctx.fillStyle = '#f7f3ec'; ellipsePath(ctx, 0, -53, 22, 6); ctx.fill();
  ctx.beginPath(); ctx.ellipse(0, -53, 18, 10, 0, Math.PI, 0); ctx.fill();
  ctx.fillStyle = '#e8b45e'; ctx.beginPath(); ctx.arc(0, -64, 5, 0, TAU); ctx.fill();
  ctx.fillStyle = '#fff6dc'; ctx.beginPath(); ctx.arc(-1.5, -65.5, 1.8, 0, TAU); ctx.fill();
  ctx.restore();
}
const TEAPOT_SPOUT = () => [TA.table.x - 78 - 56, TA.table.top + 2 - 48];

function drawCupSaucer(ctx, x, y, s = 1, tea = true) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  ellipsePath(ctx, 0, 0, 26, 6.5); ctx.fillStyle = '#f9f6f0'; ctx.fill();
  ctx.strokeStyle = 'rgba(150,130,120,0.55)'; ctx.lineWidth = 1; ctx.stroke();
  ctx.strokeStyle = '#d9b26a'; ellipsePath(ctx, 0, 0, 22, 5); ctx.stroke();
  // cup
  ctx.fillStyle = '#fbf8f2';
  ctx.beginPath(); ctx.moveTo(-17, -24); ctx.quadraticCurveTo(-16, -2, 0, -2); ctx.quadraticCurveTo(16, -2, 17, -24); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = 'rgba(150,130,120,0.6)'; ctx.stroke();
  ctx.strokeStyle = '#f2ece3'; ctx.lineWidth = 3.5; ctx.beginPath(); ctx.arc(20, -16, 6, -1.3, 1.6); ctx.stroke();
  ellipsePath(ctx, 0, -24, 17, 4.2); ctx.fillStyle = '#fbf8f2'; ctx.fill(); ctx.strokeStyle = '#d9b26a'; ctx.lineWidth = 1.2; ctx.stroke();
  if (tea) { ellipsePath(ctx, 0, -23.5, 14.5, 3.2); ctx.fillStyle = '#c9814c'; ctx.fill(); ellipsePath(ctx, -4, -24.2, 5, 1); ctx.fillStyle = 'rgba(255,230,190,0.6)'; ctx.fill(); }
  ctx.restore();
}

function drawCookiePlate(ctx, x, y, state) {
  ctx.save(); ctx.translate(x, y);
  ellipsePath(ctx, 0, 0, 38, 9); ctx.fillStyle = '#fbf8f2'; ctx.fill();
  ctx.strokeStyle = 'rgba(150,130,120,0.5)'; ctx.lineWidth = 1; ctx.stroke();
  ellipsePath(ctx, 0, -0.5, 27, 6); ctx.strokeStyle = 'rgba(230,150,110,0.6)'; ctx.stroke();
  const cookies = [[-14, -4, 0], [10, -3, 1], [-2, -9, 2], [16, -10, 3], [-18, -11, 4]];
  for (const [cx, cy, k] of cookies) {
    ctx.fillStyle = '#d9a466'; ellipsePath(ctx, cx, cy + 1.5, 11, 4.5); ctx.fill();
    ctx.fillStyle = '#eab979'; ellipsePath(ctx, cx, cy, 11, 4.5); ctx.fill();
    if (k % 2 === 0) { ctx.fillStyle = '#e0643f'; ellipsePath(ctx, cx, cy - 0.5, 3.5, 1.6); ctx.fill(); }
    else { ctx.fillStyle = '#a7703f'; for (let d = 0; d < 3; d++) { ctx.fillRect(cx - 5 + d * 4, cy - 1 + (d % 2), 1.6, 1.2); } }
  }
  ctx.restore();
}

function drawBudVase(ctx, T, x, y) {
  const sw = Math.sin(swayPhase(T, 0.5, 77)) * 1.5 * wind(T);
  ctx.strokeStyle = '#679a55'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(x, y - 20); ctx.quadraticCurveTo(x + 2, y - 50, x + 4 + sw, y - 72); ctx.stroke();
  ctx.fillStyle = '#7cb267'; ellipsePath(ctx, x - 7, y - 42, 8, 3, -0.6); ctx.fill();
  drawGerbera(ctx, x + 4 + sw, y - 76, 13, 1, 0.15);
  ctx.fillStyle = 'rgba(210,235,245,0.75)';
  ctx.beginPath(); ctx.moveTo(x - 5, y - 30); ctx.lineTo(x + 5, y - 30); ctx.quadraticCurveTo(x + 13, y - 8, x + 9, y); ctx.lineTo(x - 9, y); ctx.quadraticCurveTo(x - 13, y - 8, x - 5, y - 30); ctx.fill();
  ctx.strokeStyle = 'rgba(140,170,190,0.6)'; ctx.lineWidth = 1; ctx.stroke();
  ctx.fillStyle = 'rgba(255,255,255,0.7)'; ctx.fillRect(x - 6, y - 22, 2, 16);
}
