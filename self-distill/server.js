#!/usr/bin/env node
/*
 * 本地启动器 + 跨域代理（零依赖，需要 Node.js 18+）
 *
 *   node server.js            → 打开 http://localhost:8787
 *   PORT=9000 node server.js  → 换端口
 *
 * 作用：
 *   1. 以 http 方式提供本项目页面（比直接双击 index.html 更稳）；
 *   2. 提供 /proxy：把页面发来的请求原样转发给模型服务商，绕开浏览器的 CORS 限制。
 *      只监听 127.0.0.1，并且只接受来自本页面自己的请求，不会变成公网代理。
 *   请求里的 API Key 只是被转发，这个脚本不保存也不打印任何内容。
 */
const http = require('http');
const fs = require('fs');
const path = require('path');

const PORT = Number(process.env.PORT) || 8787;
const HOST = '127.0.0.1';
const ROOT = __dirname;
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
};
const HOP = new Set(['host', 'origin', 'referer', 'connection', 'content-length', 'x-target-url', 'accept-encoding', 'cookie', 'sec-fetch-site', 'sec-fetch-mode', 'sec-fetch-dest', 'sec-fetch-user', 'sec-ch-ua', 'sec-ch-ua-mobile', 'sec-ch-ua-platform', 'keep-alive', 'transfer-encoding', 'upgrade']);

function sameOrigin(req) {
  const o = req.headers.origin;
  if (!o) return true;
  return o === `http://localhost:${PORT}` || o === `http://${HOST}:${PORT}`;
}

async function proxy(req, res) {
  if (!sameOrigin(req)) { res.writeHead(403).end('forbidden origin'); return; }
  const target = req.headers['x-target-url'];
  let url;
  try { url = new URL(target); } catch { res.writeHead(400).end('missing or bad x-target-url'); return; }
  if (!/^https?:$/.test(url.protocol)) { res.writeHead(400).end('only http(s) targets'); return; }

  const headers = {};
  for (const [k, v] of Object.entries(req.headers)) if (!HOP.has(k.toLowerCase())) headers[k] = v;
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;

  const ac = new AbortController();
  res.on('close', () => { if (!res.writableEnded) ac.abort(); });
  let r;
  try {
    r = await fetch(url, { method: req.method, headers, body: ['GET', 'HEAD'].includes(req.method) ? undefined : body, signal: ac.signal });
  } catch (e) {
    if (ac.signal.aborted) return;
    res.writeHead(502, { 'content-type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: { message: `代理连不上 ${url.host}：${e.cause?.code || e.message}。如果需要科学上网，请给终端设置好网络后再启动。` } }));
    return;
  }
  res.writeHead(r.status, {
    'content-type': r.headers.get('content-type') || 'application/octet-stream',
    'cache-control': 'no-cache',
  });
  try {
    if (r.body) for await (const chunk of r.body) res.write(chunk);
  } catch { /* 客户端中途停止 */ }
  res.end();
}

function serveStatic(req, res) {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (p === '/') p = '/index.html';
  const file = path.normalize(path.join(ROOT, p));
  if (!file.startsWith(ROOT + path.sep) || path.basename(file) === 'server.js') { res.writeHead(404).end('not found'); return; }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404).end('not found'); return; }
    res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream', 'cache-control': 'no-cache' });
    res.end(data);
  });
}

http.createServer((req, res) => {
  const pathname = req.url.split('?')[0];
  if (pathname === '/proxy') {
    proxy(req, res).catch((e) => { if (!res.headersSent) res.writeHead(500); res.end(String(e.message)); });
  } else if (req.method === 'GET' || req.method === 'HEAD') {
    serveStatic(req, res);
  } else {
    res.writeHead(405).end();
  }
}).listen(PORT, HOST, () => {
  console.log(`\n  自我蒸馏已启动：http://localhost:${PORT}\n  （按 Ctrl+C 停止）\n`);
});
