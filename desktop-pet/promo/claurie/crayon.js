// Drawing kit for the film: everything is drawn in the same crayon look as her frames
// (beaded dark-brown outlines, flat colours with slanted grain).
(function () {
  "use strict";
  const INK = "#743A2A";
  let s = 7;
  const seed = (n) => { s = n; };
  const rnd = () => { s |= 0; s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const canvas = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };
  const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const mix = (a, b, k) => { const x = hex(a), y = hex(b); return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, "0")).join(""); };

  // ---- shapes as point lists
  const R = (x, y, w, h, r = 0) => {
    if (!r) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    const P = [], c = [[x + w - r, y + r, -90], [x + w - r, y + h - r, 0], [x + r, y + h - r, 90], [x + r, y + r, 180]];
    for (const [cx, cy, a] of c) for (let i = 0; i <= 5; i++) { const t = (a + i * 18) * Math.PI / 180; P.push([cx + Math.cos(t) * r, cy + Math.sin(t) * r]); }
    return P;
  };
  const E = (cx, cy, rx, ry = rx, a0 = 0, a1 = 360, rot = 0) => {
    const n = Math.max(12, Math.round(Math.abs(a1 - a0) / 8)), P = [], c = Math.cos(rot), d = Math.sin(rot);
    for (let i = 0; i < n + (Math.abs(a1 - a0) < 360 ? 1 : 0); i++) { const t = (a0 + (a1 - a0) * i / n) * Math.PI / 180, x = Math.cos(t) * rx, y = Math.sin(t) * ry; P.push([cx + x * c - y * d, cy + x * d + y * c]); }
    return P;
  };
  // smooth curve through points
  const S = (P, closed = false) => {
    const o = [], n = P.length, g = (i) => closed ? P[(i + n) % n] : P[Math.max(0, Math.min(n - 1, i))];
    for (let i = 0; i < (closed ? n : n - 1); i++) for (let k = 0; k < 10; k++) {
      const t = k / 10, [a, b, c, d] = [g(i - 1), g(i), g(i + 1), g(i + 2)];
      o.push([0, 1].map((j) => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t)));
    }
    if (!closed) o.push(P[n - 1]);
    return o;
  };
  const path = (g, P, closed = true) => { g.beginPath(); P.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); if (closed) g.closePath(); };

  // ---- grain
  const grainTile = (() => {
    const c = canvas(512, 512), g = c.getContext("2d"); seed(99);
    for (let i = 0; i < 2600; i++) {
      const x = rnd() * 512, y = rnd() * 512, l = 5 + rnd() * 16, light = rnd() < 0.62;
      g.strokeStyle = light ? `rgba(255,255,255,${0.08 + rnd() * 0.16})` : `rgba(90,40,20,${0.03 + rnd() * 0.07})`; g.lineWidth = 0.8 + rnd() * 1.1;
      for (const [dx, dy] of [[0, 0], [-512, 0], [0, -512], [512, 0], [0, 512]]) { g.beginPath(); g.moveTo(x + dx, y + dy); g.lineTo(x + dx + l * 0.8, y + dy - l * 0.62); g.stroke(); }
    }
    return c;
  })();
  const grain = (g, a = 1) => { g.save(); g.globalAlpha = a; g.fillStyle = g.createPattern(grainTile, "repeat"); g.fillRect(-4000, -4000, 12000, 12000); g.restore(); };

  const fill = (g, P, col, a = 1) => { g.save(); path(g, P); g.fillStyle = col; g.fill(); g.clip(); grain(g, a); g.restore(); };
  // a hand-drawn line made of overlapping wax beads
  const line = (g, P, w = 7, col = INK, closed = false, wob = 0.1) => {
    const Q = closed ? P.concat([P[0]]) : P, step = w * 0.5; let left = 0;
    g.save();
    for (let i = 0; i < Q.length - 1; i++) {
      const [x0, y0] = Q[i], [x1, y1] = Q[i + 1], L = Math.hypot(x1 - x0, y1 - y0), an = Math.atan2(y1 - y0, x1 - x0); let d = left;
      while (d < L) {
        const x = x0 + (x1 - x0) * d / L + (rnd() - 0.5) * w * wob * 2, y = y0 + (y1 - y0) * d / L + (rnd() - 0.5) * w * wob * 2;
        g.fillStyle = mix(col, rnd() < 0.5 ? "#2A100A" : "#C98A6C", rnd() * 0.18); g.globalAlpha = 0.93;
        g.beginPath(); g.ellipse(x, y, w * 0.56, w * (0.44 + rnd() * 0.1), an + (rnd() - 0.5) * 0.7, 0, 7); g.fill(); d += step;
      }
      left = d - L;
    }
    g.restore();
  };
  const obj = (g, P, col, w = 7, ink = INK) => { fill(g, P, col); line(g, P, w, ink, true); };
  // loose back-and-forth scribble inside a shape
  const scribble = (g, P, col, gap = 12, w = 4, ang = -0.6, a = 0.5) => {
    const xs = P.map((p) => p[0]), ys = P.map((p) => p[1]), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2, r = Math.hypot(Math.max(...xs) - cx, Math.max(...ys) - cy) + 10;
    g.save(); path(g, P); g.clip(); g.translate(cx, cy); g.rotate(ang); g.strokeStyle = col; g.lineWidth = w; g.lineJoin = g.lineCap = "round"; g.globalAlpha = a; g.beginPath(); let k = 1; g.moveTo(-r, -r);
    for (let y = -r; y < r; y += gap) { g.lineTo(k * (r + rnd() * 14 - 7), y + (rnd() - 0.5) * 5); k = -k; } g.stroke(); g.restore();
  };
  const layer = (fn, w = 1920, h = 1080, n = 1) => { const c = canvas(w, h), g = c.getContext("2d"); seed(n); fn(g); return c; };
  // her little orange flower
  const flower = (g, x, y, r, col = "#EE7A30", w = 5, mid = "#FFF1DA") => {
    for (let i = 0; i < 5; i++) { const a = -Math.PI / 2 + i * Math.PI * 0.4; obj(g, E(x + Math.cos(a) * r * 0.58, y + Math.sin(a) * r * 0.58, r * 0.46, r * 0.33, 0, 360, a), col, w); }
    obj(g, E(x, y, r * 0.24), mid, w * 0.8);
  };
  window.K = { INK, seed, rnd, canvas, mix, R, E, S, path, grain, fill, line, obj, scribble, layer, flower };
})();
