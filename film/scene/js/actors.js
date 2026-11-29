// actors.js — character sprites (NanoBanana variants): drawing, blinks, glow, cast shadow
'use strict';

const SPRITE_NAMES = ['stand', 'stand_blink', 'stand_half', 'stand_content', 'stand_smile',
  'sit_tea', 'sit_tea_blink', 'sit_tea_smile', 'sit_look', 'sit_read', 'sit_sleep', 'sit_wake', 'sit_wake_blink', 'chair',
  'water', 'water_smile', 'back', 'back_turn'];
const GROUP_OF = n => n.startsWith('stand') ? 'stand' : n.startsWith('sit') || n === 'chair' ? 'sit' : n.startsWith('water') ? 'water' : n === 'back_turn' ? 'back_turn' : 'back';
const ANCHOR = { stand: [453, 2489], sit: [700, 2428], water: [630, 2454], back: [494, 2451], back_turn: [494, 2451] };
const SPR = {};

async function loadSprites(base) {
  await Promise.all(SPRITE_NAMES.map(async n => {
    const img = new Image();
    img.src = `${base}/${n}.png`;
    try { await img.decode(); } catch (e) { console.warn('missing sprite', n); return; }
    // 1/4 res silhouette for shadows & glow
    const q = 0.25, sw = Math.ceil(img.width * q), sh = Math.ceil(img.height * q);
    const sil = makeCanvas(sw, sh), sc = sil.getContext('2d');
    sc.drawImage(img, 0, 0, sw, sh);
    sc.globalCompositeOperation = 'source-in'; sc.fillStyle = '#5f5876'; sc.fillRect(0, 0, sw, sh);
    const glow = makeCanvas(sw, sh), gc = glow.getContext('2d');
    gc.drawImage(img, 0, 0, sw, sh);
    gc.globalCompositeOperation = 'source-in'; gc.fillStyle = '#ffe2bf'; gc.fillRect(0, 0, sw, sh);
    // half-res copy: faster & cleaner when drawn small
    const hw = Math.ceil(img.width / 2), hh = Math.ceil(img.height / 2);
    const half = makeCanvas(hw, hh), hc = half.getContext('2d');
    hc.imageSmoothingQuality = 'high'; hc.drawImage(img, 0, 0, hw, hh);
    SPR[n] = { img, half, sil, glow, w: img.width, h: img.height, anchor: ANCHOR[GROUP_OF(n)] };
  }));
}

// blink helper: returns [name, overlayName, overlayAlpha]
// states: [[t, spriteName], ...] (piecewise constant), blinks: [t,...]
// blinkMap: openName -> closedName (and optional halfName)
function faceAt(lt, states, blinks = [], blinkMap = {}) {
  let cur = states[0][1];
  for (const [t, n] of states) if (lt >= t) cur = n;
  for (const tb of blinks) {
    const d = lt - tb;
    if (d < 0 || d > 0.24) continue;
    const m = blinkMap[cur];
    if (!m) break;
    const closed = m.closed, half = m.half;
    if (d < 0.05 || d > 0.17) return half ? [half, null, 0] : [cur, closed, 0.55];
    return [closed, null, 0];
  }
  return [cur, null, 0];
}
const BLINKS = {
  stand: { closed: 'stand_blink', half: 'stand_half' },
  stand_smile: { closed: 'stand_content' },
  sit_tea: { closed: 'sit_tea_blink' },
  sit_wake: { closed: 'sit_wake_blink' },
  water: { closed: 'water_smile' },
};

// draw an actor in world space. spec: {name, over, overA, x, y, s, alpha, glow, breathe, T, sway}
function drawActor(ctx, cam, P, spec) {
  const sp = SPR[spec.name];
  if (!sp) return;
  camTransform(ctx, cam, 1);
  const T = spec.T || 0;
  const s = spec.s;
  const [ax, ay] = sp.anchor;
  ctx.save();
  ctx.translate(spec.x, spec.y);
  if (spec.rot) ctx.rotate(spec.rot);
  if (spec.breathe !== false) {
    const b = Math.sin(T * TAU / 3.8 + (spec.phase || 0));
    ctx.rotate(0.0035 * Math.sin(T * TAU / 6.5 + 1));
    ctx.scale(1 - 0.0015 * b, 1 + 0.0045 * b);
  }
  const screenScale = s * cam.z;
  const src = screenScale < 0.42 ? 'half' : 'img';
  const srcScale = src === 'half' ? 2 : 1;
  const dx = -ax * s, dy = -ay * s, dw = sp.w * s, dh = sp.h * s;
  ctx.globalAlpha = spec.alpha == null ? 1 : spec.alpha;
  // backlight halo
  if (spec.glow > 0) {
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    ctx.globalAlpha *= spec.glow * (0.45 + 0.75 * smooth((P.tod - 0.1) / 0.8));
    ctx.filter = `blur(${Math.max(2, 9 * cam.z * s / 0.25)}px)`;
    ctx.drawImage(sp.glow, dx, dy, dw, dh);
    ctx.restore();
  }
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(sp[src], dx, dy, dw, dh);
  if (spec.over && SPR[spec.over] && spec.overA > 0) {
    const o = SPR[spec.over];
    ctx.globalAlpha = (spec.alpha == null ? 1 : spec.alpha) * spec.overA;
    ctx.drawImage(o[src], dx, dy, o.w * s, o.h * s);
  }
  ctx.restore();
}

// cast shadow from the sprite silhouette, projected away from the sun on the deck
function drawSpriteShadow(ctx, cam, c, tod) {
  const sp = SPR[c.name];
  if (!sp) return;
  const [ax, ay] = sp.anchor;
  const hgt = c.h || ay * c.s;
  const [tx, ty] = shadowTip(c.x, c.y, hgt, tod);
  const vx = tx - c.x, vy = ty - c.y;
  ctx.save();
  ctx.translate(c.x, c.y);
  // maps sprite local (x, y_up<0) -> deck
  ctx.transform(1, 0, -vx / hgt, -vy / hgt, 0, 0);
  ctx.filter = 'blur(3px)';
  ctx.globalAlpha *= (c.a || 1) * 1.15;
  ctx.drawImage(sp.sil, -ax * c.s, -ay * c.s, sp.w * c.s, sp.h * c.s);
  ctx.restore();
}
