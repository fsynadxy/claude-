// world.js — sky, sun, clouds, sea, distant hills, the seaside town
'use strict';

// ---------------------------------------------------------------- sky
function drawSky(ctx, cam, P, horizon, p = 0.5) {
  camTransform(ctx, cam, p);
  const g = ctx.createLinearGradient(0, horizon - 2000, 0, horizon);
  g.addColorStop(0, rgb(mixc(P.skyTop, [10, 20, 60], 0.15)));
  g.addColorStop(0.35, rgb(P.skyTop));
  g.addColorStop(0.68, rgb(P.skyMid));
  g.addColorStop(0.88, rgb(P.skyLow));
  g.addColorStop(1, rgb(P.horizon));
  ctx.fillStyle = g;
  ctx.fillRect(-4000, horizon - 4000, 10000, 4000);
  ctx.fillStyle = rgb(P.horizon);
  ctx.fillRect(-4000, horizon - 1, 10000, 1200);
  // warm glow band around the sun side of the horizon
  const [sx] = sunPos(P.tod);
  const gl = ctx.createRadialGradient(sx, horizon, 0, sx, horizon, 1300);
  const ga = lerp(0.25, 0.75, smooth(P.tod / 0.9));
  gl.addColorStop(0, rgba(P.glow, ga));
  gl.addColorStop(0.45, rgba(P.glow, ga * 0.35));
  gl.addColorStop(1, rgba(P.glow, 0));
  ctx.fillStyle = gl;
  ctx.save(); ctx.scale(1, 0.55);
  ctx.fillRect(-4000, (horizon - 1600) / 0.55, 10000, 1700 / 0.55);
  ctx.restore();
  // stars at dusk
  if (P.star > 0.01) {
    const r = rng(77);
    for (let i = 0; i < 140; i++) {
      const x = -600 + r() * 3200, y = horizon - 1500 + r() * 1300;
      const tw = 0.6 + 0.4 * Math.sin(i * 3.1 + performanceTime * (1.5 + r()));
      const a = P.star * clamp((horizon - 150 - y) / 500) * tw * (0.35 + 0.65 * r());
      if (a <= 0.01) continue;
      ctx.fillStyle = `rgba(255,248,235,${a})`;
      const s = 1 + r() * 1.6;
      ctx.fillRect(x, y, s, s);
    }
  }
}
let performanceTime = 0; // set every frame by main (deterministic "clock" for twinkles)

function drawSun(ctx, cam, P, horizon, p = 0.5, dy = 0) {
  camTransform(ctx, cam, p);
  let [sx, sy] = sunPos(P.tod); sy += dy;
  // big atmospheric glow
  ctx.save();
  ctx.globalCompositeOperation = 'screen';
  const R = lerp(700, 900, smooth(P.tod));
  const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, R);
  const a = lerp(0.55, 0.8, smooth(P.tod));
  g.addColorStop(0, rgba(P.sun, a));
  g.addColorStop(0.12, rgba(P.glow, a * 0.55));
  g.addColorStop(0.4, rgba(P.glow, a * 0.16));
  g.addColorStop(1, rgba(P.glow, 0));
  ctx.fillStyle = g;
  ctx.fillRect(sx - R, sy - R, R * 2, R * 2);
  // disc (clipped by horizon)
  ctx.beginPath(); ctx.rect(-4000, -4000, 10000, horizon + 4000); ctx.clip();
  const d = ctx.createRadialGradient(sx, sy, 0, sx, sy, 58);
  d.addColorStop(0, 'rgba(255,255,250,1)');
  d.addColorStop(0.55, rgba(mixc(P.sun, [255, 255, 255], 0.5), 1));
  d.addColorStop(1, rgba(P.sun, 0));
  ctx.fillStyle = d;
  ctx.beginPath(); ctx.arc(sx, sy, 58, 0, TAU); ctx.fill();
  ctx.restore();
}

// ---------------------------------------------------------------- clouds
function genCloud(seed, w, h) {
  const r = rng(seed);
  const circles = [];
  const n = 5 + Math.floor(r() * 4);
  for (let i = 0; i < n; i++) {
    const u = i / (n - 1);
    const rad = h * (0.28 + 0.22 * r()) * (1 - 0.35 * Math.abs(u - 0.5) * 2);
    circles.push({ x: -w / 2 + w * u, y: -rad * 0.55, r: rad });
  }
  const m = 3 + Math.floor(r() * 4);
  for (let k = 0; k < m; k++) {
    const u = (k + 0.5) / m;
    const x = (u - 0.5) * w * 0.75 + (r() - 0.5) * w * 0.12;
    const rad = h * (0.42 + 0.35 * r()) * (1 - 0.55 * Math.abs(u - 0.5) * 2);
    circles.push({ x, y: -h * 0.42 - rad * 0.35 + r() * h * 0.1, r: rad });
  }
  return { circles, w, h };
}

function cloudPath(ctx, cl, dx, dy, k) {
  ctx.beginPath();
  for (const c of cl.circles) { ctx.moveTo(c.x * 1 + dx + c.r * k, c.y + dy); ctx.arc(c.x + dx, c.y + dy, c.r * k, 0, TAU); }
}

function drawCloud(ctx, cl, x, y, s, P, alpha = 1) {
  ctx.save();
  ctx.translate(x, y); ctx.scale(s, s);
  ctx.globalAlpha = alpha;
  // flat-ish base
  ctx.beginPath(); ctx.rect(-cl.w, -cl.h * 3, cl.w * 2, cl.h * 3 + cl.h * 0.06); ctx.clip();
  // shadow body
  cloudPath(ctx, cl, 0, cl.h * 0.03, 1);
  const top = -cl.h * 1.25;
  const gs = ctx.createLinearGradient(0, top, 0, cl.h * 0.05);
  gs.addColorStop(0, rgb(mixc(P.cloudShade, P.cloudMid, 0.4)));
  gs.addColorStop(1, rgb(P.cloudShade));
  ctx.fillStyle = gs; ctx.fill();
  // lit body
  cloudPath(ctx, cl, -cl.h * 0.03, -cl.h * 0.07, 0.94);
  const gl = ctx.createLinearGradient(0, top, 0, 0);
  gl.addColorStop(0, rgb(P.cloudLit));
  gl.addColorStop(0.55, rgb(mixc(P.cloudLit, P.cloudMid, 0.5)));
  gl.addColorStop(1, rgb(P.cloudMid));
  ctx.fillStyle = gl; ctx.fill();
  // bright crown highlights
  ctx.globalAlpha = alpha;
  cloudPath(ctx, cl, -cl.h * 0.03, -cl.h * 0.07, 0.94); ctx.clip();
  const hl = rgb(mixc(P.cloudLit, [255, 255, 255], 0.7));
  for (const c of cl.circles) {
    if (c.y > -cl.h * 0.3) continue;
    const hx = c.x - c.r * 0.2, hy = c.y - c.r * 0.35, hr = c.r * 0.75;
    const g = ctx.createRadialGradient(hx, hy, 0, hx, hy, hr);
    g.addColorStop(0, rgba(mixc(P.cloudLit, [255, 255, 255], 0.7), 0.5)); g.addColorStop(1, rgba(mixc(P.cloudLit, [255, 255, 255], 0.7), 0));
    ctx.fillStyle = g; ctx.fillRect(hx - hr, hy - hr, hr * 2, hr * 2);
  }
  ctx.restore();
}

function drawWisp(ctx, x, y, w, h, P, a) {
  ctx.save();
  ctx.translate(x, y); ctx.scale(1, h / w);
  const g = ctx.createRadialGradient(0, 0, 0, 0, 0, w);
  g.addColorStop(0, rgba(P.cloudLit, a));
  g.addColorStop(0.5, rgba(P.cloudLit, a * 0.4));
  g.addColorStop(1, rgba(P.cloudLit, 0));
  ctx.fillStyle = g; ctx.fillRect(-w, -w, w * 2, w * 2);
  ctx.restore();
}

// cloud time: clouds drift slowly, then race during the time-lapse
function cloudTime(T) {
  // integral of speed(T): speed 1 normally, ramps to 7 between 80-90 (time-lapse), back to 1.3 after
  const seg = [[0, 1], [79, 1], [82, 7], [89, 7], [93, 1.4], [200, 1.4]];
  let acc = 0;
  for (let i = 0; i < seg.length - 1; i++) {
    const [t0, v0] = seg[i], [t1, v1] = seg[i + 1];
    if (T <= t0) break;
    const te = Math.min(T, t1);
    // trapezoid of linear speed ramp
    const vte = lerp(v0, v1, (te - t0) / (t1 - t0));
    acc += (te - t0) * (v0 + vte) / 2;
  }
  return acc;
}

const CLOUDS = {};
function buildCloudField(name, seed, count, area) {
  const r = rng(seed);
  const list = [];
  for (let i = 0; i < count; i++) {
    const p = lerp(area.pMin, area.pMax, r());
    const y = lerp(area.y0, area.y1, Math.pow(r(), 0.8));
    const w = lerp(area.wMin, area.wMax, r()) * lerp(1.1, 0.45, Math.pow((y - area.y0) / (area.y1 - area.y0), 2));
    list.push({
      cl: genCloud(seed * 100 + i, w, w * lerp(0.32, 0.5, r())),
      x0: lerp(area.x0, area.x1, r()), y,
      p, speed: lerp(4, 10, r()) * (0.4 + p), s: 1,
    });
  }
  list.sort((a, b) => a.p - b.p);
  CLOUDS[name] = { list, area };
}
function drawClouds(ctx, cam, P, T, name) {
  const field = CLOUDS[name];
  const ct = cloudTime(T);
  const span = field.area.x1 - field.area.x0 + 1400;
  for (const c of field.list) {
    camTransform(ctx, cam, c.p);
    let x = c.x0 + c.speed * ct;
    x = ((x - field.area.x0 + 700) % span + span) % span + field.area.x0 - 700;
    // distant clouds fade into the horizon haze
    const far = clamp((c.y - (field.area.y1 - 250)) / 250);
    drawCloud(ctx, c.cl, x, c.y, 1, P, 1 - far * 0.35);
  }
  // high thin wisps
  const r = rng(field.area.seedW || 5);
  for (let i = 0; i < 7; i++) {
    const p = 0.3 + r() * 0.15;
    camTransform(ctx, cam, p);
    let x = field.area.x0 + r() * (field.area.x1 - field.area.x0) + ct * 6;
    x = ((x - field.area.x0) % span + span) % span + field.area.x0 - 400;
    drawWisp(ctx, x, field.area.y0 - 200 + r() * 500, 260 + r() * 300, 16 + r() * 14, P, 0.55);
  }
}

// ---------------------------------------------------------------- distant land & town (pre-rendered)
const TOWN_COLORS = {
  walls: ['#f6efe2', '#f3e3cf', '#f4ddd3', '#f7ead0', '#eef0ea', '#f2e6dc', '#e9e4dc', '#f5d9c4'],
  roofs: ['#d98a63', '#c96f52', '#e0a06c', '#7f97b8', '#6fa4a0', '#c8805e', '#b86a52', '#8aa6c2', '#d7956f'],
  trees: ['#86b877', '#6fa66a', '#9cc483', '#5f9862'],
};

function drawHouse(c, x, yb, w, h, s, r, haze, hazeA) {
  const pick = a => a[Math.floor(r() * a.length)];
  const mixH = col => rgb(mixc(hex(col), haze, hazeA));
  const wall = pick(TOWN_COLORS.walls), roof = pick(TOWN_COLORS.roofs);
  const side = w * (0.18 + r() * 0.12);
  // side wall (shaded)
  c.fillStyle = rgb(mixc(mixc(hex(wall), [150, 140, 160], 0.25), haze, hazeA));
  c.fillRect(x + w, yb - h, side, h);
  c.fillStyle = mixH(wall);
  c.fillRect(x, yb - h, w, h);
  // roof
  const rh = h * (0.35 + r() * 0.3);
  const type = r();
  c.fillStyle = mixH(roof);
  c.beginPath();
  if (type < 0.55) { // gable facing us
    c.moveTo(x - 2 * s, yb - h); c.lineTo(x + w / 2, yb - h - rh); c.lineTo(x + w + 2 * s, yb - h);
    c.closePath(); c.fill();
    c.fillStyle = rgb(mixc(mixc(hex(roof), [80, 50, 60], 0.25), haze, hazeA));
    c.beginPath(); c.moveTo(x + w / 2, yb - h - rh); c.lineTo(x + w + side + 2 * s, yb - h - rh * 0.55); c.lineTo(x + w + side + 2 * s, yb - h); c.lineTo(x + w + 2 * s, yb - h); c.closePath(); c.fill();
  } else if (type < 0.85) { // hip roof
    c.moveTo(x - 3 * s, yb - h); c.lineTo(x + w * 0.2, yb - h - rh * 0.8); c.lineTo(x + w + side * 0.8, yb - h - rh * 0.8); c.lineTo(x + w + side + 3 * s, yb - h);
    c.closePath(); c.fill();
  } else { // flat roof with parapet
    c.fillStyle = rgb(mixc(mixc(hex(wall), [255, 255, 255], 0.3), haze, hazeA));
    c.fillRect(x - s, yb - h - 3 * s, w + side + 2 * s, 3 * s);
  }
  // windows
  const ww = Math.max(2, 5 * s), wh = Math.max(2, 7 * s);
  const cols = Math.max(1, Math.floor((w - 4 * s) / (ww * 2.2)));
  const rows = Math.max(1, Math.floor((h - 6 * s) / (wh * 2)));
  const glass = rgb(mixc([92, 120, 156], haze, hazeA * 0.8));
  const lights = [];
  for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) {
    if (r() < 0.18) continue;
    const wx = x + (w - cols * ww * 2.2) / 2 + i * ww * 2.2 + ww * 0.6;
    const wy = yb - h + 4 * s + j * wh * 2;
    c.fillStyle = glass; c.fillRect(wx, wy, ww, wh);
    if (r() < 0.55) lights.push([wx, wy, ww, wh]);
  }
  return lights;
}

function drawTree(c, x, yb, s, r, haze, hazeA) {
  const col = hex(TOWN_COLORS.trees[Math.floor(r() * 4)]);
  const n = 3 + Math.floor(r() * 3);
  for (let i = 0; i < n; i++) {
    const rx = (r() - 0.5) * 16 * s, ry = -8 * s - r() * 14 * s, rr = (7 + r() * 7) * s;
    c.fillStyle = rgb(mixc(mixc(col, [40, 70, 60], 0.25), haze, hazeA));
    c.beginPath(); c.arc(x + rx, yb + ry + rr * 0.15, rr, 0, TAU); c.fill();
    c.fillStyle = rgb(mixc(col, haze, hazeA));
    c.beginPath(); c.arc(x + rx - rr * 0.12, yb + ry - rr * 0.1, rr * 0.85, 0, TAU); c.fill();
  }
}

// builds an offscreen panorama: hills + cape + lighthouse + town rows.
function buildPanorama(opt) {
  const res = opt.res || 1.5;
  const cw = Math.ceil((opt.x1 - opt.x0) * res), ch = Math.ceil((opt.y1 - opt.y0) * res);
  const day = makeCanvas(cw, ch), night = makeCanvas(cw, ch);
  const c = day.getContext('2d'), n = night.getContext('2d');
  c.setTransform(res, 0, 0, res, -opt.x0 * res, -opt.y0 * res);
  n.setTransform(res, 0, 0, res, -opt.x0 * res, -opt.y0 * res);
  const r = rng(opt.seed);
  const haze = hex('#cfe2ef');
  const hz = opt.horizon;
  // far hills (left)
  c.fillStyle = rgb(mixc(hex('#8fb0c8'), haze, 0.45));
  c.beginPath(); c.moveTo(opt.x0, hz + 2);
  for (let x = opt.x0; x <= opt.hillsEnd; x += 20) {
    const u = (x - opt.x0) / (opt.hillsEnd - opt.x0);
    const y = hz - opt.hillH * (0.55 + 0.45 * Math.sin(u * 3.2 + 0.6)) * (1 - Math.pow(u, 3)) - 8 * noise1(x * 0.01, 3);
    c.lineTo(x, y);
  }
  c.lineTo(opt.hillsEnd, hz + 2); c.closePath(); c.fill();
  c.fillStyle = rgb(mixc(hex('#7fa6a0'), haze, 0.3));
  c.beginPath(); c.moveTo(opt.x0, hz + 2);
  for (let x = opt.x0; x <= opt.hillsEnd * 0.75; x += 16) {
    const u = (x - opt.x0) / (opt.hillsEnd * 0.75 - opt.x0);
    c.lineTo(x, hz - opt.hillH * 0.45 * (0.6 + 0.4 * Math.sin(u * 5 + 2)) * (1 - u * u) - 4 * noise1(x * 0.03, 4));
  }
  c.lineTo(opt.hillsEnd * 0.75, hz + 2); c.closePath(); c.fill();
  // cape (right) with lighthouse
  c.fillStyle = rgb(mixc(hex('#79a88a'), haze, 0.35));
  c.beginPath(); c.moveTo(opt.capeX0, hz + 2);
  for (let x = opt.capeX0; x <= opt.x1; x += 14) {
    const u = (x - opt.capeX0) / (opt.x1 - opt.capeX0);
    c.lineTo(x, hz - opt.capeH * Math.pow(Math.sin(Math.min(1, u * 2.2) * Math.PI / 2), 1.5) - 3 * noise1(x * 0.04, 6));
  }
  c.lineTo(opt.x1, hz + 2); c.closePath(); c.fill();
  // cliff face
  c.fillStyle = rgb(mixc(hex('#c9b8a2'), haze, 0.35));
  c.beginPath(); c.moveTo(opt.capeX0, hz + 2); c.lineTo(opt.capeX0 + opt.capeH * 1.5, hz - opt.capeH * 0.55); c.lineTo(opt.capeX0 + opt.capeH * 2.4, hz + 2); c.closePath(); c.fill();
  const lx = opt.lightX, ly = hz - opt.capeH * 0.98, ls = opt.lightS;
  c.fillStyle = '#f8f4ee'; c.beginPath();
  c.moveTo(lx - 5 * ls, ly); c.lineTo(lx - 3.4 * ls, ly - 30 * ls); c.lineTo(lx + 3.4 * ls, ly - 30 * ls); c.lineTo(lx + 5 * ls, ly); c.closePath(); c.fill();
  c.fillStyle = '#e0855c';
  c.fillRect(lx - 4.4 * ls, ly - 12 * ls, 8.8 * ls, 4 * ls);
  c.fillRect(lx - 3.9 * ls, ly - 22 * ls, 7.8 * ls, 3.5 * ls);
  c.fillStyle = '#5c6f86'; c.fillRect(lx - 3 * ls, ly - 35 * ls, 6 * ls, 5 * ls);
  c.fillStyle = '#e0855c'; c.beginPath(); c.moveTo(lx - 4 * ls, ly - 35 * ls); c.lineTo(lx, ly - 40 * ls); c.lineTo(lx + 4 * ls, ly - 35 * ls); c.closePath(); c.fill();
  opt.lighthouse = [lx, ly - 32.5 * ls, ls];
  // town rows, far -> near
  const allLights = [];
  for (let row = 0; row < opt.rows; row++) {
    const u = row / (opt.rows - 1);
    const yb = lerp(opt.townY0, opt.townY1, Math.pow(u, 1.35));
    const s = lerp(opt.s0, opt.s1, Math.pow(u, 1.5));
    const hazeA = lerp(opt.hazeFar == null ? 0.42 : opt.hazeFar, opt.hazeNear == null ? 0.04 : opt.hazeNear, u);
    let x = opt.x0 - r() * 60 * s;
    while (x < opt.x1) {
      if (opt.skip && opt.skip(x, row)) { x += 40 * s; continue; }
      if (r() < 0.22) {
        drawTree(c, x + 8 * s, yb, s, r, haze, hazeA); x += (14 + r() * 14) * s; continue;
      }
      const w = (26 + r() * 40) * s, h = (18 + r() * 26) * s * (r() < 0.08 ? 2.2 : 1);
      const ls2 = drawHouse(c, x, yb + r() * 4 * s, w, h, s, r, haze, hazeA);
      for (const l of ls2) allLights.push(l);
      x += w + (4 + r() * 10) * s;
      if (r() < 0.3) { drawTree(c, x, yb + 2 * s, s * 0.8, r, haze, hazeA); x += 8 * s; }
    }
  }
  // night window lights
  n.globalCompositeOperation = 'lighter';
  for (const [x, y, w, h] of allLights) {
    n.fillStyle = 'rgba(255,214,140,0.95)'; n.fillRect(x, y, w, h);
    const g = n.createRadialGradient(x + w / 2, y + h / 2, 0, x + w / 2, y + h / 2, w * 2.2);
    g.addColorStop(0, 'rgba(255,190,110,0.35)'); g.addColorStop(1, 'rgba(255,190,110,0)');
    n.fillStyle = g; n.fillRect(x - w * 2, y - w * 2, w * 5, w * 5);
  }
  return { day, night, opt, res };
}

function drawSea(ctx, cam, P, T, horizon, y1, p) {
  camTransform(ctx, cam, p);
  const g = ctx.createLinearGradient(0, horizon, 0, y1);
  g.addColorStop(0, rgb(mixc(P.sea, P.horizon, 0.45)));
  g.addColorStop(0.25, rgb(P.sea));
  g.addColorStop(1, rgb(P.seaDeep));
  ctx.fillStyle = g; ctx.fillRect(-4000, horizon, 10000, y1 - horizon + 1400);
  // sun path glitter
  const [sx] = sunPos(P.tod);
  ctx.save();
  ctx.globalCompositeOperation = 'screen';
  const r = rng(9);
  const glow = lerp(0.35, 1, smooth(P.tod / 0.8));
  for (let i = 0; i < 220; i++) {
    const v = Math.pow(r(), 1.4);
    const y = horizon + 2 + v * (y1 - horizon);
    const spread = 40 + v * 420;
    const x = sx + (r() - 0.5) * 2 * spread * (0.4 + r());
    const ph = r() * TAU, f = 1.5 + r() * 3;
    const a = Math.max(0, Math.sin(T * f + ph)) * glow * (1 - Math.abs(x - sx) / (spread * 1.4));
    if (a <= 0.02) continue;
    ctx.fillStyle = rgba(mixc(P.sun, [255, 255, 255], 0.5), a * 0.9);
    const len = 4 + v * 16;
    ctx.fillRect(x - len / 2, y, len, 1 + v * 1.5);
  }
  ctx.restore();
}

function drawPanorama(ctx, cam, pano, P, T, p) {
  camTransform(ctx, cam, p);
  const o = pano.opt;
  ctx.drawImage(pano.day, o.x0, o.y0, o.x1 - o.x0, o.y1 - o.y0);
  // lighthouse beam at dusk
  const night = clamp((P.tod - 0.95) / 0.25);
  if (night > 0) {
    ctx.save();
    ctx.globalAlpha = night;
    ctx.globalCompositeOperation = 'lighter';
    ctx.drawImage(pano.night, o.x0, o.y0, o.x1 - o.x0, o.y1 - o.y0);
    const [lx, ly, ls] = o.lighthouse;
    const pulse = 0.6 + 0.4 * Math.sin(T * 2.2);
    const g = ctx.createRadialGradient(lx, ly, 0, lx, ly, 40 * ls);
    g.addColorStop(0, `rgba(255,236,180,${0.9 * pulse})`); g.addColorStop(1, 'rgba(255,236,180,0)');
    ctx.fillStyle = g; ctx.fillRect(lx - 40 * ls, ly - 40 * ls, 80 * ls, 80 * ls);
    ctx.restore();
  }
}

// tiny sailboats
function drawBoats(ctx, cam, P, T, horizon, p, list) {
  camTransform(ctx, cam, p);
  for (const b of list) {
    const x = b.x + b.v * T, y = horizon + b.dy;
    const s = b.s;
    ctx.fillStyle = rgb(mixc([255, 252, 246], P.haze, 0.25));
    ctx.beginPath(); ctx.moveTo(x, y - 1 * s); ctx.lineTo(x, y - 14 * s); ctx.lineTo(x + 8 * s, y - 2 * s); ctx.closePath(); ctx.fill();
    ctx.fillStyle = rgb(mixc([240, 236, 230], P.haze, 0.3));
    ctx.beginPath(); ctx.moveTo(x - 1 * s, y - 2 * s); ctx.lineTo(x - 1 * s, y - 10 * s); ctx.lineTo(x - 5 * s, y - 2 * s); ctx.closePath(); ctx.fill();
    ctx.fillStyle = rgb(mixc([90, 100, 130], P.sea, 0.3));
    ctx.fillRect(x - 6 * s, y - 1.5 * s, 14 * s, 2 * s);
  }
}

// far flying birds (little "v"s)
function drawFarBirds(ctx, cam, P, T, p, flock) {
  camTransform(ctx, cam, p);
  ctx.strokeStyle = rgba(mixc([70, 80, 110], P.skyMid, 0.35), 0.85);
  ctx.lineCap = 'round';
  for (const b of flock) {
    const lt = T - b.t0;
    if (lt < 0 || lt > b.dur) continue;
    const x = b.x + b.vx * lt, y = b.y + b.vy * lt + 6 * Math.sin(lt * 0.8 + b.ph);
    const flap = Math.sin(lt * b.f + b.ph);
    const s = b.s;
    ctx.lineWidth = 1.6 * s;
    ctx.beginPath();
    ctx.moveTo(x - 7 * s, y - 3 * s * flap);
    ctx.quadraticCurveTo(x - 3 * s, y - 1 * s - 2 * s * flap, x, y);
    ctx.quadraticCurveTo(x + 3 * s, y - 1 * s - 2 * s * flap, x + 7 * s, y - 3 * s * flap);
    ctx.stroke();
  }
}
