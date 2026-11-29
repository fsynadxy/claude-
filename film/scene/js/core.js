// core.js — math, noise, colour, palette (time of day), camera helpers
'use strict';
const W = 1920, H = 1080, FPS = 30;
const DURATION = 133.2;

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const invlerp = (a, b, x) => clamp((x - a) / (b - a));
const smooth = t => { t = clamp(t); return t * t * (3 - 2 * t); };
const TAU = Math.PI * 2;
const Ease = {
  inOut: t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; },
  out: t => { t = clamp(t); return 1 - Math.pow(1 - t, 3); },
  in: t => { t = clamp(t); return t * t * t; },
  sine: t => { t = clamp(t); return -(Math.cos(Math.PI * t) - 1) / 2; },
  outBack: t => { t = clamp(t); const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
  outQuad: t => { t = clamp(t); return 1 - (1 - t) * (1 - t); },
};

function rng(seed) {
  let s = seed >>> 0;
  return function () {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), 1 | t);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function hash1(n) { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }
function noise1(x, seed = 0) {
  const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
  return lerp(hash1(i + seed * 101.3), hash1(i + 1 + seed * 101.3), u) * 2 - 1;
}
// gentle breeze 0..1 with occasional gusts
function wind(t) {
  return clamp(0.5 + 0.28 * noise1(t * 0.32, 1) + 0.16 * noise1(t * 0.9, 2) + 0.06 * Math.sin(t * 2.1));
}
// integral-ish phase for swaying things (keeps motion smooth while amplitude varies)
function swayPhase(t, f = 1, seed = 0) { return t * f * TAU + 0.6 * noise1(t * 0.2, seed + 7); }

// ---------- colour ----------
function hex(h) {
  h = h.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function mixc(a, b, t) { return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)]; }
function rgba(c, a = 1) { return `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`; }
function rgb(c) { return `rgb(${c[0] | 0},${c[1] | 0},${c[2] | 0})`; }

// ---------- time of day ----------
// 0 = early afternoon, .5 golden hour, .85 sunset, 1 late sunset, 1.3 dusk
const TOD_KEYS = [[0, 0], [78.5, 0.02], [89, 0.42], [99.8, 0.66], [107.8, 0.82], [115.8, 0.98], [128, 1.3], [134, 1.3]];
function todAt(T) {
  for (let i = 0; i < TOD_KEYS.length - 1; i++) {
    const [t0, v0] = TOD_KEYS[i], [t1, v1] = TOD_KEYS[i + 1];
    if (T <= t1) return lerp(v0, v1, Ease.sine(invlerp(t0, t1, T)));
  }
  return TOD_KEYS[TOD_KEYS.length - 1][1];
}

const PAL_KEYS = [
  { k: 0.0, skyTop: '#3f8fd8', skyMid: '#7fbcec', skyLow: '#bfe0f6', horizon: '#eaf5fb', glow: '#fff6dc',
    cloudLit: '#ffffff', cloudMid: '#eef4fb', cloudShade: '#b5c9e4', sun: '#fffdf0',
    sea: '#7fb9df', seaDeep: '#5d9fd0', haze: '#d3e6f3', ambient: '#ffffff', warm: '#fff1d6', warmA: 0.0,
    shadow: '#9fa6c8', lightA: 0.0, star: 0 },
  { k: 0.45, skyTop: '#4d86cf', skyMid: '#93b9e2', skyLow: '#e8d9c8', horizon: '#ffe2b4', glow: '#ffd58f',
    cloudLit: '#fff4dc', cloudMid: '#f6e4d2', cloudShade: '#b8b2cc', sun: '#fff2c2',
    sea: '#9cb9d6', seaDeep: '#6f97c2', haze: '#efdcc6', ambient: '#fff0dc', warm: '#ffcf8a', warmA: 0.12,
    shadow: '#9a95bb', lightA: 0.18, star: 0 },
  { k: 0.82, skyTop: '#3e57a0', skyMid: '#a27fae', skyLow: '#f2a184', horizon: '#ffc27c', glow: '#ffb067',
    cloudLit: '#ffc59a', cloudMid: '#f2a48f', cloudShade: '#8e72a3', sun: '#ffe3a0',
    sea: '#c79aa8', seaDeep: '#7d78a8', haze: '#f0b9a0', ambient: '#ffe0c8', warm: '#ff9e62', warmA: 0.2,
    shadow: '#7d6f9f', lightA: 0.2, star: 0 },
  { k: 1.0, skyTop: '#2f4185', skyMid: '#8b6aa5', skyLow: '#ec8d74', horizon: '#ffb070', glow: '#ff9a5a',
    cloudLit: '#ffab86', cloudMid: '#e08d8c', cloudShade: '#6e5f92', sun: '#ffd38a',
    sea: '#b88aa0', seaDeep: '#5f5f95', haze: '#e3a08f', ambient: '#f6cdb8', warm: '#ff8c55', warmA: 0.22,
    shadow: '#6a5f92', lightA: 0.2, star: 0.1 },
  { k: 1.3, skyTop: '#1a2357', skyMid: '#47478a', skyLow: '#9c6c96', horizon: '#e19983', glow: '#e88a6a',
    cloudLit: '#d9a0b4', cloudMid: '#ab84aa', cloudShade: '#5f5a8c', sun: '#ffb27a',
    sea: '#6d6a98', seaDeep: '#3b3f74', haze: '#8d7196', ambient: '#b9b2d6', warm: '#ff8f6a', warmA: 0.12,
    shadow: '#3f3d6e', lightA: 0.12, star: 1 },
];
const _palCache = new Map();
function palette(tod) {
  const key = Math.round(tod * 2000);
  if (_palCache.has(key)) return _palCache.get(key);
  let a = PAL_KEYS[0], b = PAL_KEYS[PAL_KEYS.length - 1];
  for (let i = 0; i < PAL_KEYS.length - 1; i++) {
    if (tod >= PAL_KEYS[i].k && tod <= PAL_KEYS[i + 1].k) { a = PAL_KEYS[i]; b = PAL_KEYS[i + 1]; break; }
  }
  if (tod > PAL_KEYS[PAL_KEYS.length - 1].k) a = b;
  const t = a === b ? 0 : (tod - a.k) / (b.k - a.k);
  const P = { tod };
  for (const name in a) {
    if (name === 'k') continue;
    if (typeof a[name] === 'string') P[name] = mixc(hex(a[name]), hex(b[name]), t);
    else P[name] = lerp(a[name], b[name], t);
  }
  _palCache.set(key, P);
  return P;
}
// sun position in "terrace" world space (front view). horizon y = 520
function sunPos(tod) {
  const keys = [[0, 1660, -900], [0.45, 1580, 40], [0.66, 1530, 250], [0.82, 1490, 400], [1.0, 1450, 492], [1.3, 1420, 600]];
  for (let i = 0; i < keys.length - 1; i++) {
    if (tod <= keys[i + 1][0]) {
      const t = (tod - keys[i][0]) / (keys[i + 1][0] - keys[i][0]);
      return [lerp(keys[i][1], keys[i + 1][1], t), lerp(keys[i][2], keys[i + 1][2], t)];
    }
  }
  return [1420, 600];
}

// ---------- camera ----------
// cam = {x, y, z} : world point at screen centre and zoom.
// parallax p: 0 = infinitely far (fixed), 1 = stage plane.
const REF = { x: 960, y: 540, z: 1 };
function camTransform(ctx, cam, p = 1) {
  const z = 1 + (cam.z - 1) * p;
  const cx = REF.x + (cam.x - REF.x) * p;
  const cy = REF.y + (cam.y - REF.y) * p;
  ctx.setTransform(z, 0, 0, z, W / 2 - cx * z, H / 2 - cy * z);
}
function keyCam(lt, keys, easeFn = Ease.inOut) {
  // keys: [[time, {x,y,z}], ...]
  if (lt <= keys[0][0]) return { ...keys[0][1] };
  for (let i = 0; i < keys.length - 1; i++) {
    const [t0, a] = keys[i], [t1, b] = keys[i + 1];
    if (lt <= t1) {
      const e = easeFn((lt - t0) / (t1 - t0));
      return { x: lerp(a.x, b.x, e), y: lerp(a.y, b.y, e), z: lerp(a.z, b.z, e) };
    }
  }
  return { ...keys[keys.length - 1][1] };
}
// soft hand-held float so locked-off shots feel alive
function camFloat(cam, T, amt = 1) {
  return { x: cam.x + amt * 3 * noise1(T * 0.25, 11), y: cam.y + amt * 2 * noise1(T * 0.22, 12), z: cam.z };
}

// ---------- canvases ----------
function makeCanvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

// path helpers
function ellipsePath(ctx, x, y, rx, ry, rot = 0) { ctx.beginPath(); ctx.ellipse(x, y, Math.max(0.01, rx), Math.max(0.01, ry), rot, 0, TAU); }
function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath(); ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r); ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
}
