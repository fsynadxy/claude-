/* 存储：
 * - 在 claude.ai 里打开：存进你 claude.ai 账号下这个页面的私有空间（data/users/<你的id>/，别人包括页面作者都看不到），
 *   换手机、换电脑都在；同时在本机浏览器留一份副本。
 * - 其他情况：存在本机浏览器的 IndexedDB（容量大），失败时退回 localStorage。
 */
const Store = (() => {
  const DB = 'self-distill';
  const OS = 'kv';
  const CHUNK = 50000; // 每个云端文档最多 256 KiB，中文 3 字节/字，留足余量
  let dbp = null;
  let mode = 'local';

  /* ---------- 本机 IndexedDB ---------- */
  function open() {
    if (dbp) return dbp;
    dbp = new Promise((resolve, reject) => {
      if (!('indexedDB' in window)) return reject(new Error('no indexedDB'));
      const req = indexedDB.open(DB, 1);
      req.onupgradeneeded = () => req.result.createObjectStore(OS);
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return dbp;
  }

  async function localGet(key) {
    try {
      const db = await open();
      return await new Promise((resolve, reject) => {
        const r = db.transaction(OS, 'readonly').objectStore(OS).get(key);
        r.onsuccess = () => resolve(r.result);
        r.onerror = () => reject(r.error);
      });
    } catch {
      try {
        const s = localStorage.getItem(DB + ':' + key);
        return s ? JSON.parse(s) : undefined;
      } catch {
        return undefined;
      }
    }
  }

  async function localSet(key, val) {
    try {
      const db = await open();
      await new Promise((resolve, reject) => {
        const tx = db.transaction(OS, 'readwrite');
        tx.objectStore(OS).put(val, key);
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error);
      });
    } catch {
      try { localStorage.setItem(DB + ':' + key, JSON.stringify(val)); } catch { /* 存不下就算了，云端/导出备份兜底 */ }
    }
  }

  /* ---------- claude.ai 云端 ---------- */
  let cloudP = null;
  function cloud() {
    if (cloudP) return cloudP;
    cloudP = (async () => {
      const [db, user] = await Promise.all([Cap('db'), Cap('user')]);
      if (!db || !user) return null;
      const id = await user.id().catch(() => null);
      if (!id) return null;
      return { db, base: 'data/users/' + id };
    })().catch(() => null);
    return cloudP;
  }

  const last = {}; // key -> 上次写入的分块，只重写变了的块
  let chain = Promise.resolve(); // 同一时间只写一次

  function split(str) {
    const parts = [];
    let i = 0;
    while (i < str.length) {
      let end = Math.min(i + CHUNK, str.length);
      const c = str.charCodeAt(end - 1);
      if (end < str.length && c >= 0xd800 && c <= 0xdbff) end--; // 不把 emoji 的代理对切开
      parts.push(str.slice(i, end));
      i = end;
    }
    return parts.length ? parts : [''];
  }

  async function cloudGet(c, key) {
    const meta = await c.db.doc(`${c.base}/${key}-meta`).get();
    if (!meta.exists) return undefined;
    const n = Number(meta.data().n) || 0;
    const snaps = await Promise.all(Array.from({ length: n }, (_, i) => c.db.doc(`${c.base}/${key}-c${i}`).get()));
    const parts = snaps.map((s) => (s.exists ? s.data().s : null));
    if (parts.some((p) => typeof p !== 'string')) throw new Error('云端数据不完整');
    const val = JSON.parse(parts.join(''));
    last[key] = parts;
    return val;
  }

  async function cloudSet(c, key, val) {
    const parts = split(JSON.stringify(val));
    const prev = last[key] || [];
    let changed = parts.length !== prev.length;
    for (let i = 0; i < parts.length; i++) {
      if (parts[i] === prev[i]) continue;
      await c.db.doc(`${c.base}/${key}-c${i}`).set({ s: parts[i] });
      changed = true;
    }
    if (changed) await c.db.doc(`${c.base}/${key}-meta`).set({ n: parts.length, at: Date.now() });
    for (let i = parts.length; i < prev.length; i++) await c.db.doc(`${c.base}/${key}-c${i}`).delete();
    last[key] = parts;
  }

  /* ---------- 对外接口 ---------- */
  async function get(key) {
    const c = await cloud();
    if (c) {
      mode = 'cloud';
      try {
        const v = await cloudGet(c, key);
        if (v !== undefined) return v;
      } catch (e) {
        console.warn('读取云端数据失败，改用本机副本', e);
      }
    }
    return localGet(key);
  }

  function set(key, val) {
    const run = async () => {
      await localSet(key, val);
      const c = await cloud();
      if (!c) return;
      try {
        await cloudSet(c, key, val);
      } catch (e) {
        if (e && e.code === 'unavailable') {
          await new Promise((r) => setTimeout(r, 800 + Math.random() * 800));
          await cloudSet(c, key, val);
        } else {
          throw new Error(e?.code === 'quota_exceeded' ? '云端空间满了，请导出备份后删掉一些导入的聊天记录' : (e?.message || '云端保存失败'));
        }
      }
    };
    chain = chain.then(run, run);
    return chain;
  }

  return { get, set, mode: () => mode };
})();
