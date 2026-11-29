// overlook.js — set B: behind her at the railing, looking out over the seaside town
'use strict';
const TB = { horizon: 430, railTop: 700, sunDy: -95 };
let PANO_A = null, PANO_B = null;
const BOATS_A = [{ x: 300, v: 2.2, dy: 14, s: 0.9 }, { x: 1180, v: -1.4, dy: 26, s: 1.1 }, { x: 1750, v: 1.1, dy: 9, s: 0.7 }];
const BOATS_B = [{ x: 380, v: 3.0, dy: 22, s: 1.6 }, { x: 1250, v: -2.0, dy: 40, s: 2.0 }, { x: 1700, v: 1.6, dy: 14, s: 1.2 }, { x: 820, v: 1.0, dy: 60, s: 2.4 }];
const FLOCK = (() => {
  const r = rng(808), l = [];
  for (let i = 0; i < 5; i++) l.push({ t0: 29 + i * 0.25 + r() * 0.3, dur: 14, x: 1300 + i * 26 + r() * 20, y: 230 + i * 12 + r() * 14, vx: -58 - r() * 6, vy: -6, f: 7 + r() * 2, ph: r() * TAU, s: 1.1 + r() * 0.3 });
  for (let i = 0; i < 3; i++) l.push({ t0: 80 + i * 0.4, dur: 20, x: 2100 + i * 30, y: 160 + i * 18, vx: -110, vy: 4, f: 8, ph: r() * TAU, s: 0.9 });
  return l;
})();

function buildPanoramas() {
  PANO_A = buildPanorama({
    x0: -900, x1: 2900, y0: 380, y1: 820, horizon: TA.horizon, res: 1.4, seed: 101,
    hillsEnd: 1050, hillH: 70, capeX0: 1380, capeH: 26, lightX: 1830, lightS: 0.9,
    townY0: 584, townY1: 800, rows: 7, s0: 0.42, s1: 1.2, hazeFar: 0.62, hazeNear: 0.34,
  });
  PANO_B = buildPanorama({
    x0: -500, x1: 2500, y0: 300, y1: 1100, horizon: TB.horizon, res: 1.4, seed: 202,
    hillsEnd: 900, hillH: 95, capeX0: 1320, capeH: 40, lightX: 1880, lightS: 1.5,
    townY0: 500, townY1: 1090, rows: 10, s0: 0.5, s1: 2.9, hazeFar: 0.58, hazeNear: 0.06,
  });
}

// ground behind town rows so the sea never shows between near houses
function drawTownGround(ctx, cam, P, y0, p) {
  camTransform(ctx, cam, p);
  const g = ctx.createLinearGradient(0, y0, 0, y0 + 600);
  g.addColorStop(0, rgb(mixc(hex('#a9c79a'), P.haze, 0.35)));
  g.addColorStop(1, '#8fb07c');
  ctx.fillStyle = g; ctx.fillRect(-3000, y0, 8000, 1600);
}

function drawOverlook(ctx, cam, P, T, opts) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  drawSky(ctx, cam, P, TB.horizon, 0.35);
  drawSun(ctx, cam, P, TB.horizon, 0.35, TB.sunDy);
  drawClouds(ctx, cam, P, T, 'B');
  drawSea(ctx, cam, P, T, TB.horizon, 560, 0.45);
  drawBoats(ctx, cam, P, T, TB.horizon, 0.45, BOATS_B);
  drawTownGround(ctx, cam, P, 506, 0.55);
  drawPanorama(ctx, cam, PANO_B, P, T, 0.55);
  drawFarBirds(ctx, cam, P, T, 0.4, FLOCK);
  // railing close to camera, at her depth
  camTransform(ctx, cam, 1);
  const top = TB.railTop;
  for (let x = -60; x < 2100; x += 96) {
    ctx.fillStyle = '#f2ece3'; ctx.fillRect(x, top + 30, 24, 600);
    ctx.fillStyle = '#d6ccbf'; ctx.fillRect(x + 15, top + 30, 9, 600);
    ctx.fillStyle = '#e7dfd4'; ctx.fillRect(x - 4, top + 200, 32, 14);
  }
  const tg = ctx.createLinearGradient(0, top, 0, top + 40);
  tg.addColorStop(0, '#fffdf8'); tg.addColorStop(0.5, '#f1e9de'); tg.addColorStop(1, '#cfc4b6');
  ctx.fillStyle = tg; ctx.fillRect(-200, top, 2400, 40);
  ctx.fillStyle = rgba(mixc(P.glow, [255, 255, 255], 0.4), 0.7); ctx.fillRect(-200, top - 2, 2400, 3);
  drawBigPlanter(ctx, cam, P, T, 1300, top);
  // her
  if (opts.actor) drawActor(ctx, cam, P, opts.actor);
}

function drawBigPlanter(ctx, cam, P, T, x, top) {
  const w = 520, y = top - 70;
  const wd = wind(T);
  const r = rng(99);
  // trailing vines in front
  for (let i = 0; i < 12; i++) {
    const vx = x + 20 + r() * (w - 40), len = 80 + r() * 150;
    const sw = Math.sin(swayPhase(T, 0.3, i)) * 10 * wd;
    ctx.strokeStyle = '#6f9a5e'; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(vx, y + 60); ctx.quadraticCurveTo(vx + sw * 0.5, y + 60 + len * 0.5, vx + sw, y + 60 + len); ctx.stroke();
    for (let k = 1; k <= 5; k++) {
      const u = k / 5.5;
      drawHeartLeaf(ctx, vx + sw * u * u + (k % 2 ? 9 : -9), y + 60 + len * u + 10, 15, k % 2 ? 2.6 : -2.6, k % 2 ? '#88bb70' : '#73a862');
    }
  }
  ctx.fillStyle = '#b98a62'; ctx.fillRect(x, y, w, 76);
  ctx.fillStyle = '#a77753'; ctx.fillRect(x, y + 25, w, 3); ctx.fillRect(x, y + 50, w, 3);
  ctx.fillStyle = '#d2a37a'; ctx.fillRect(x - 5, y - 4, w + 10, 9);
  for (let i = 0; i < 18; i++) {
    const fx = x + 16 + r() * (w - 32), fy = y - 10 - r() * 50;
    const sw = Math.sin(swayPhase(T, 0.4, i + 3)) * 4 * wd;
    ctx.fillStyle = '#76a965'; ellipsePath(ctx, fx + sw * 0.5, fy + 22, 16, 8, r() - 0.5); ctx.fill();
    const col = r() < 0.55 ? '#f08a4f' : (r() < 0.5 ? '#fbf3e4' : '#f6b57a');
    drawDaisy(ctx, fx + sw, fy, 11 + r() * 5, col, '#f6c84c', 9);
  }
}
