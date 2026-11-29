// shots.js — the storyboard. Every cut sits on a bar line of the 90 BPM track.
'use strict';
const BAR = 60 / 90 * 4;
const D = k => 1.132 + BAR * k; // downbeats

// ---------------------------------------------------------------- terrace compositor
let LAYER = null;
function terraceScene(ctx, cam, T, o) {
  const P = palette(todAt(T));
  const blur = o.bgBlur || 0;
  const bg = blur > 0 ? LAYER.getContext('2d') : ctx;
  if (blur > 0) { bg.setTransform(1, 0, 0, 1, 0, 0); bg.clearRect(0, 0, W, H); }
  // ---- background group
  drawSky(bg, cam, P, TA.horizon, 0.5);
  drawSun(bg, cam, P, TA.horizon, 0.5);
  drawClouds(bg, cam, P, T, 'A');
  drawSea(bg, cam, P, T, TA.horizon, 640, 0.5);
  drawBoats(bg, cam, P, T, TA.horizon, 0.5, BOATS_A);
  drawTownGround(bg, cam, P, 562, 0.6);
  drawPanorama(bg, cam, PANO_A, P, T, 0.6);
  if (o.farBirds) drawFarBirds(bg, cam, P, T, 0.5, FLOCK);
  drawRailing(bg, cam, P);
  drawRailPlanter(bg, cam, P, T, 1850, 230);
  drawHut(bg, cam, P, T, { curtainOpen: o.curtainOpen || 0, curtainLater: !!o.curtainLater });
  drawDeck(bg, cam, P);
  // shadows on the deck
  const casters = [];
  casters.push({ kind: 'blob', x: 548, y: 842, rx: 38, h: 260, a: 0.8 });
  casters.push({ kind: 'blob', x: 702, y: 842, rx: 85, h: 120, a: 0.7 });
  casters.push({ kind: 'blob', x: TA.table.x, y: TA.table.base, rx: 120, h: 250, a: 0.9, crx: 150 });
  if (o.chair) casters.push({ kind: 'sprite', name: 'chair', x: TA.sit.x, y: TA.sit.y, s: TA.sit.s, h: 430, crx: 110 });
  for (const a of o.actors || []) if (a.shadow !== false) casters.push({ kind: 'sprite', name: a.name, x: a.x, y: a.y, s: a.s, a: a.alpha == null ? 1 : a.alpha, crx: a.crx || 70 });
  drawDeckShadows(bg, cam, P, casters);
  if (o.chimeInBg !== false && !o.chimeSharp) drawChime(bg, cam, P, T);
  if (blur > 0) {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.filter = `blur(${blur}px)`;
    ctx.drawImage(LAYER, 0, 0);
    ctx.filter = 'none';
  }
  // ---- midground
  const mid = o.midBlur ? (() => { const c = LAYER.getContext('2d'); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); return c; })() : ctx;
  drawMonstera(mid, cam, P, T, 548, 842);
  drawPlantStand(mid, cam, P, T, o.bloom || 0, { wetPot: o.wetPot || 0 });
  drawTable(mid, cam, P, T, o.table || {});
  if (o.chair) drawActor(mid, cam, P, { name: 'chair', x: TA.sit.x, y: TA.sit.y, s: TA.sit.s, breathe: false });
  if (o.midBlur) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.filter = `blur(${o.midBlur}px)`; ctx.drawImage(LAYER, 0, 0); ctx.filter = 'none'; }
  const acts = (o.actors || []).slice().sort((a, b) => a.y - b.y);
  for (const a of acts) {
    if (a.behindCurtain) { drawActor(ctx, cam, P, { ...a, T }); continue; }
  }
  if (o.curtainLater) { camTransform(ctx, cam, 1); drawCurtain(ctx, P, T, o.curtainOpen || 0); }
  for (const a of acts) if (!a.behindCurtain) drawActor(ctx, cam, P, { ...a, T });
  if (o.steam) for (const s of o.steam) { camTransform(ctx, cam, 1); drawSteam(ctx, s.x, s.y, T, s.s || 1, s.a == null ? 1 : s.a, s.seed || 0); }
  if (o.water) { camTransform(ctx, cam, 1); drawWaterStream(ctx, T, o.water.x, o.water.y, o.water.on0, o.water.on1, o.water.targetY, o.water.vx, o.water.vy); }
  if (o.bird) { camTransform(ctx, cam, 1); drawBird(ctx, o.bird.x, o.bird.y, o.bird.s, o.bird); }
  if (o.before) o.before(ctx, cam, P);
  if (o.chimeSharp) drawChime(ctx, cam, P, T);
  if (o.after) o.after(ctx, cam, P);
  return P;
}

// ---------------------------------------------------------------- helpers
const STAND = (name, x = TA.stand.x, y = TA.stand.y, s = TA.stand.s, extra = {}) => ({ name, x, y, s, glow: 0.18, ...extra });
const SIT = (name, extra = {}) => ({ name, x: TA.sit.x, y: TA.sit.y, s: TA.sit.s, glow: 0.2, crx: 110, ...extra });
const CUP_STEAM = { x: TA.sit.x + (560 - 700) * TA.sit.s, y: TA.sit.y - (2428 - 795) * TA.sit.s };
function crossActor(base, nameA, nameB, lt, t0, dur) {
  const u = smooth((lt - t0) / dur);
  if (u <= 0) return { ...base, name: nameA };
  if (u >= 1) return { ...base, name: nameB };
  return { ...base, name: nameA, over: nameB, overA: u };
}
function withFace(base, lt, states, blinks) {
  const [n, over, overA] = faceAt(lt, states, blinks, BLINKS);
  return { ...base, name: n, over, overA };
}

// ---------------------------------------------------------------- shots
const SHOTS = [
  { // 1. the sky, tilting down onto the empty terrace
    name: 'open', t0: 0, t1: D(4),
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0.0, { x: 960, y: -560, z: 1.0 }], [9.6, { x: 960, y: 548, z: 1.0 }]], Ease.inOut), T, 0.6);
      const P = terraceScene(ctx, cam, T, {
        chair: true, table: { cup: true }, farBirds: false,
        steam: [{ x: TEAPOT_SPOUT()[0], y: TEAPOT_SPOUT()[1], s: 0.6, a: 0.6 }],
      });
      return { P, cam, petals: 0.35, motes: 0.6, title: lt };
    },
  },
  { // 2. she steps out through the curtain
    name: 'enter', t0: D(4), t1: D(7),
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 905, y: 560, z: 1.08 }], [8, { x: 920, y: 556, z: 1.13 }]], Ease.sine), T);
      const u = clamp((lt - 0.35) / 2.6);
      const e = Ease.outQuad(u);
      const x = lerp(270, TA.stand.x, e), y = lerp(TA.door.bottom + 2, TA.stand.y, e);
      const s = TA.stand.s * lerp(0.645, 1, e);
      const bob = u > 0 && u < 1 ? -Math.abs(Math.sin(u * Math.PI * 4)) * 9 * (1 - u * 0.4) : 0;
      const rot = u > 0 && u < 1 ? 0.012 * Math.sin(u * Math.PI * 4) : 0;
      const alpha = clamp((lt - 0.3) / 0.45);
      const curtainOpen = smooth((lt - 0.1) / 0.8) * (1 - smooth((lt - 2.0) / 1.4));
      const face = withFace(STAND('stand', x, y + bob, s, { rot, alpha, behindCurtain: u < 0.16, inhale: 0 }), lt,
        [[0, 'stand'], [4.6, 'stand_content'], [6.55, 'stand_smile']], [3.4, 7.5]);
      const P = terraceScene(ctx, cam, T, {
        chair: true, table: { cup: true }, curtainOpen, curtainLater: true, actors: [face],
        steam: [{ x: TEAPOT_SPOUT()[0], y: TEAPOT_SPOUT()[1], s: 0.6, a: 0.5 }],
      });
      return { P, cam, petals: 0.45, motes: 0.6 };
    },
  },
  { // 3. close: she breathes in the breeze
    name: 'breeze', t0: D(7), t1: D(10), xin: 0.7,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 906, y: 512, z: 2.3 }], [8.6, { x: 906, y: 494, z: 2.62 }]], t => t), T, 0.8);
      const face = withFace(STAND('stand', TA.stand.x, TA.stand.y, TA.stand.s, { glow: 0.28 }), lt,
        [[0, 'stand'], [2.5, 'stand_content'], [5.1, 'stand_smile']], [1.0, 6.7]);
      const P = terraceScene(ctx, cam, T, { chair: true, table: { cup: true }, actors: [face], bgBlur: 6 });
      return { P, cam, petals: 1.0, petalSize: 1.5, motes: 0.9 };
    },
  },
  { // 4. from behind: the view over the town, then she looks back
    name: 'view', t0: D(10), t1: D(14), xin: 0.9,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 975, y: 545, z: 1.0 }], [10.7, { x: 945, y: 528, z: 1.085 }]], Ease.sine), T, 0.7);
      const P = palette(todAt(T));
      const actor = crossActor({ x: 720, y: 1445, s: 0.5, glow: 0.3, T, phase: 0.5 }, 'back', 'back_turn', lt, 7.8, 0.35);
      drawOverlook(ctx, cam, P, T, { actor });
      return { P, cam, petals: 0.5, motes: 0.5, sunDy: TB.sunDy };
    },
  },
  { // 5a. watering the flowers
    name: 'water', t0: D(14), t1: D(17), xin: 0.8,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 845, y: 702, z: 1.5 }], [8, { x: 812, y: 690, z: 1.62 }]], Ease.sine), T);
      const sx = 960 + (7 - 630) * TA.stand.s, sy = 985 - (2454 - 1242) * TA.stand.s;
      const face = withFace({ name: 'water', x: 960, y: 985, s: TA.stand.s, glow: 0.18, breathe: true }, lt,
        [[0, 'water'], [3.2, 'water_smile'], [5.1, 'water']], [1.0, 6.9]);
      const P = terraceScene(ctx, cam, T, {
        chair: true, table: { cup: true }, actors: [face], wetPot: smooth((lt - 1) / 4),
        water: { x: sx, y: sy, on0: D(14) + 0.6, on1: D(14) + 7.5, targetY: 690, vx: -380, vy: -60 },
      });
      return { P, cam, petals: 0.3, motes: 0.7 };
    },
  },
  { // 5b. the bud opens
    name: 'bloom', t0: D(17), t1: D(20),
    draw(ctx, T, lt) {
      const pull = keyCam(lt, [[0, { x: 702, y: 612, z: 3.45 }], [3.2, { x: 706, y: 600, z: 3.75 }], [8, { x: 700, y: 606, z: 3.25 }]], Ease.inOut);
      const cam = camFloat(pull, T, 0.5);
      const bloom = Ease.outBack((lt - 1.0) / 1.67);
      const P = terraceScene(ctx, cam, T, {
        chair: true, table: { cup: true }, bloom: Math.max(0, bloom), wetPot: 1, bgBlur: 9,
        after(c, cam, P) {
          camTransform(c, cam, 1);
          const b = GERB.bud;
          sparkleBurst(c, b.x, b.y, lt - 2.55, 14, 46, 5, '255,244,214');
          // water beads glinting on leaves
          const beads = [[676, 660], [732, 652], [694, 676], [748, 640], [660, 646]];
          beads.forEach(([x, y], i) => {
            c.fillStyle = 'rgba(225,245,255,0.8)'; c.beginPath(); c.arc(x, y, 2.2, 0, TAU); c.fill();
            drawSparkle(c, x - 0.6, y - 0.6, 5, Math.max(0, Math.sin(T * 2.2 + i * 1.7)) * 0.9, 0.3);
          });
        },
      });
      return { P, cam, petals: 0.55, motes: 0.8 };
    },
  },
  { // 6. tea time: teapot, then pan to her
    name: 'tea', t0: D(20), t1: D(24), xin: 1.2,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1232, y: 648, z: 3.0 }], [3.6, { x: 1250, y: 642, z: 3.12 }], [6.6, { x: 1585, y: 612, z: 2.22 }], [10.7, { x: 1590, y: 606, z: 2.34 }]], Ease.inOut), T, 0.6);
      const face = withFace(SIT('sit_tea'), lt, [[0, 'sit_tea'], [8.0, 'sit_tea_smile']], [6.2]);
      const [px, py] = TEAPOT_SPOUT();
      const P = terraceScene(ctx, cam, T, {
        table: { cup: false }, actors: [face], bgBlur: 7,
        steam: [{ x: px, y: py, s: 0.55, a: 0.8 }, { x: CUP_STEAM.x, y: CUP_STEAM.y, s: 0.5, a: 0.9, seed: 1.3 }],
      });
      return { P, cam, petals: 0.25, motes: 0.9 };
    },
  },
  { // 7a. a little bird drops by
    name: 'bird-in', t0: D(24), t1: D(26),
    draw(ctx, T, lt) {
      const cam = camFloat({ x: 1300, y: 652, z: 2.9 }, T, 0.8);
      let bird;
      const land = [1296, 724];
      if (lt < 1.35) {
        const u = clamp(lt / 1.35);
        const e = Ease.out(u);
        bird = { x: lerp(1040, land[0], e), y: lerp(470, land[1], e) - Math.sin(u * Math.PI) * 30, fly: true, wing: Math.sin(lt * 32) * 1.1, facing: 1, tilt: lerp(0.25, 0, u) };
      } else {
        const h1 = hopPos(lt, 2.5, 0.28, land[0], land[1], 1318, 726, 14);
        bird = { x: h1.x, y: h1.y, squash: lt < 1.48 ? 0.85 : h1.squash, facing: 1, tail: Math.sin(lt * 9) * 0.03 };
        if (lt > 1.6 && lt < 2.4) bird.head = 0.25 * Math.sin((lt - 1.6) * 7);
        const peck = (a, b) => (lt > a && lt < b) ? Math.sin((lt - a) / (b - a) * Math.PI) : 0;
        bird.peck = Math.max(peck(3.1, 3.45), peck(3.65, 4.0));
        bird.chirp = lt > 4.4 && lt < 4.75 ? Math.abs(Math.sin((lt - 4.4) * 18)) : 0;
        bird.blink = lt > 2.0 && lt < 2.12;
      }
      bird.s = 46;
      const face = withFace(SIT('sit_tea'), lt, [[0, 'sit_tea']], []);
      const P = terraceScene(ctx, cam, T, {
        table: { cup: false }, actors: [face], bgBlur: 7, bird,
        after(c, cam, P) {
          camTransform(c, cam, 1);
          for (let i = 0; i < 2; i++) { const u = (lt - 4.4 - i * 0.25) / 1.1; if (u > 0 && u < 1) drawNote(c, 1318 + 16 + u * 30 + i * 12, 690 - u * 40 - i * 6, 1.2, Math.sin(Math.PI * u)); }
          if (lt < 1.6) sparkleBurst(c, land[0], land[1] - 10, lt - 1.3, 6, 22, 3, '255,250,235');
        },
        steam: [{ x: CUP_STEAM.x, y: CUP_STEAM.y, s: 0.5, a: 0.8, seed: 1.3 }],
      });
      return { P, cam, petals: 0.3, motes: 0.9 };
    },
  },
  { // 7b. she notices it and smiles
    name: 'bird-friend', t0: D(26), t1: D(29),
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1468, y: 640, z: 1.95 }], [8, { x: 1478, y: 630, z: 2.07 }]], t => t), T, 0.7);
      let actor = SIT('sit_look');
      if (lt > 4.5) actor = crossActor(SIT(''), 'sit_look', 'sit_tea_smile', lt, 4.5, 0.3);
      const hp = hopPos(lt, 0.9, 0.32, 1318, 726, 1388, 728, 22);
      const hp2 = hopPos(lt, 5.1, 0.22, hp.x, hp.y, hp.x, hp.y, 10);
      const hp3 = hopPos(lt, 5.6, 0.22, hp.x, hp.y, hp.x + 6, hp.y, 10);
      const pos = lt < 5.0 ? hp : lt < 5.5 ? hp2 : hp3;
      const bird = { x: pos.x, y: pos.y, squash: pos.squash, s: 46, facing: 1, tail: Math.sin(lt * 8) * 0.03 };
      if (lt > 1.6 && lt < 2.8) bird.head = -0.3 * smooth((lt - 1.6) / 0.3) * (1 - smooth((lt - 2.5) / 0.3));
      const chirpAt = [2.9, 3.3, 6.2];
      bird.chirp = chirpAt.reduce((m, t) => Math.max(m, lt > t && lt < t + 0.28 ? Math.abs(Math.sin((lt - t) * 20)) : 0), 0);
      bird.blink = (lt > 4.0 && lt < 4.12) || (lt > 7.2 && lt < 7.32);
      const P = terraceScene(ctx, cam, T, {
        table: { cup: false }, actors: [actor], bgBlur: 5, bird,
        steam: [{ x: CUP_STEAM.x, y: CUP_STEAM.y, s: 0.5, a: 0.75, seed: 1.3 }],
        after(c, cam, P) {
          camTransform(c, cam, 1);
          chirpAt.forEach((t, i) => { const u = (lt - t) / 1.3; if (u > 0 && u < 1) drawNote(c, pos.x + 20 + u * 36 + (i % 2) * 10, 684 - u * 54, 1.25, Math.sin(Math.PI * u), i % 2 ? '#f0a070' : '#e8855a'); });
          // a soft heart of light between them when she smiles
          sparkleBurst(c, 1500, 560, lt - 4.6, 8, 40, 21, '255,236,210');
        },
      });
      return { P, cam, petals: 0.45, motes: 1 };
    },
  },
  { // 8. reading while the afternoon slips by (time-lapse)
    name: 'reading', t0: D(29), t1: D(33), xin: 1.0,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1150, y: 600, z: 1.1 }], [10.7, { x: 1265, y: 612, z: 1.3 }]], Ease.sine), T, 0.6);
      const hops = [[2.2, 1080, 1120], [5.2, 1120, 1168], [8.4, 1168, 1196]];
      let bx = 1080, sq = 1, by = TA.railTop + 1;
      for (const [t, a, b] of hops) { const hp = hopPos(lt, t, 0.3, a, by, b, by, 14); if (lt >= t - 0.12) { bx = hp.x; sq = hp.squash; by = hp.y; } }
      const bird = { x: bx, y: by, squash: sq, s: 30, facing: lt > 7 ? -1 : 1, head: 0.2 * Math.sin(lt * 0.9), blink: (lt % 3.1) < 0.1 };
      const P = terraceScene(ctx, cam, T, {
        table: { cup: true }, actors: [SIT('sit_read', { glow: 0.25 })], bird, farBirds: true,
        steam: [{ x: TA.table.x + 100, y: TA.table.top - 22, s: 0.45, a: clamp(1 - lt / 8) }],
      });
      return { P, cam, petals: 0.3, motes: 0.7 };
    },
  },
  { // 9a. dozing off; the bird keeps her company
    name: 'nap', t0: D(33), t1: D(37), xin: 1.0,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1545, y: 640, z: 1.95 }], [10.7, { x: 1572, y: 652, z: 2.2 }]], t => t), T, 0.5);
      const actor = crossActor(SIT('', { glow: 0.35 }), 'sit_read', 'sit_sleep', lt, 1.6, 1.4);
      let bird;
      const from = [1196, TA.railTop + 1], to = [1402, 726];
      if (lt < 3.4) bird = { x: from[0], y: from[1], facing: 1, s: 30, head: 0.25 * Math.sin(lt * 1.3) };
      else if (lt < 4.3) {
        const u = clamp((lt - 3.4) / 0.9);
        bird = { x: lerp(from[0], to[0], u), y: lerp(from[1], to[1], u) - Math.sin(u * Math.PI) * 60, fly: true, wing: Math.sin(lt * 34) * 1.1, facing: 1, s: lerp(30, 46, u) };
      } else {
        bird = { x: to[0], y: to[1], facing: 1, s: 46, squash: lt < 4.42 ? 0.86 : 1 };
        bird.fluff = smooth((lt - 6.2) / 1.0);
        bird.sleep = lt > 7.2;
        bird.blink = lt > 6.6 && lt < 6.72;
        bird.head = 0.12 * smooth((lt - 7.2) / 0.8);
      }
      const P = terraceScene(ctx, cam, T, {
        table: { cup: true }, actors: [actor], bgBlur: 4, bird,
        after(c, cam, P) {
          camTransform(c, cam, 1);
          if (lt > 7.6) for (let i = 0; i < 3; i++) {
            const u = ((lt - 7.6 + i * 0.9) % 2.7) / 2.7;
            c.save(); c.globalAlpha = Math.sin(Math.PI * u) * 0.8; c.fillStyle = '#ffffff';
            c.font = `italic ${10 + u * 8}px "Cormorant Garamond", serif`;
            c.fillText('z', 1420 + u * 26 + i * 4, 690 - u * 46); c.restore();
          }
        },
      });
      return { P, cam, petals: 0.45, motes: 1 };
    },
  },
  { // 9b. the wind chime against the sunset
    name: 'chime', t0: D(37), t1: D(40), xin: 1.0,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 648, y: 318, z: 3.6 }], [8, { x: 640, y: 296, z: 3.9 }]], Ease.sine), T, 0.5);
      const P = terraceScene(ctx, cam, T, {
        table: { cup: true }, actors: [SIT('sit_sleep', { glow: 0.35 })], bgBlur: 10, chimeSharp: true,
        before(c, cam, P) { drawBokeh(c, T, P, 1); },
        after(c, cam, P) {
          camTransform(c, cam, 1);
          const [a] = chimeAngles(T);
          const bx = TA.chime.x - Math.sin(a) * 70, by = TA.chime.y + Math.cos(a) * 70;
          [1.33, 4.0, 6.67].forEach((t, i) => sparkleBurst(c, bx, by, lt - t, 7, 30, 40 + i, '255,240,215'));
        },
      });
      return { P, cam, petals: 0.55, motes: 1 };
    },
  },
  { // 10a. she wakes to the sunset
    name: 'wake', t0: D(40), t1: D(43), xin: 1.2,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1585, y: 622, z: 2.12 }], [8, { x: 1580, y: 612, z: 2.3 }]], t => t), T, 0.5);
      let actor;
      if (lt < 1.8) actor = crossActor(SIT('', { glow: 0.5 }), 'sit_sleep', 'sit_wake', lt, 0.7, 1.1);
      else actor = withFace(SIT('sit_wake', { glow: 0.5 }), lt, [[0, 'sit_wake']], [3.3, 6.1]);
      let bird;
      const at = [1402, 726];
      if (lt < 5.4) {
        bird = { x: at[0], y: at[1], s: 46, facing: 1, fluff: 1 - smooth((lt - 1.4) / 0.6), sleep: lt < 1.5, head: lt > 2.2 && lt < 3.2 ? 0.25 * Math.sin((lt - 2.2) * 6) : 0 };
        bird.chirp = lt > 4.2 && lt < 4.5 ? Math.abs(Math.sin((lt - 4.2) * 20)) : 0;
      } else {
        const u = clamp((lt - 5.4) / 1.6);
        bird = { x: lerp(at[0], 1060, Ease.in(u)), y: lerp(at[1], 380, u) - Math.sin(u * Math.PI) * 40, fly: true, wing: Math.sin(lt * 34) * 1.1, facing: -1, s: 46, tilt: -0.2 };
      }
      const P = terraceScene(ctx, cam, T, {
        table: { cup: true }, actors: [actor], bgBlur: 4, bird,
        after(c, cam, P) {
          camTransform(c, cam, 1);
          const u = (lt - 4.2) / 1.2; if (u > 0 && u < 1) drawNote(c, at[0] + 20 + u * 30, 690 - u * 50, 1.25, Math.sin(Math.PI * u));
        },
      });
      return { P, cam, petals: 0.4, motes: 1.1 };
    },
  },
  { // 10b. pull back and up into the dusk sky
    name: 'end', t0: D(43), t1: DURATION,
    draw(ctx, T, lt) {
      const cam = camFloat(keyCam(lt, [[0, { x: 1580, y: 612, z: 2.3 }], [5.6, { x: 990, y: 560, z: 1.0 }], [11.5, { x: 960, y: -260, z: 1.0 }], [20, { x: 960, y: -300, z: 1.0 }]], Ease.inOut), T, 0.4);
      const P = terraceScene(ctx, cam, T, { table: { cup: true }, actors: [SIT('sit_wake', { glow: 0.45 })] });
      return { P, cam, petals: 0.3 * (1 - smooth((lt - 6) / 4)), motes: 0.8, ending: lt };
    },
  },
];
SHOTS.forEach((s, i) => { s.index = i; });
