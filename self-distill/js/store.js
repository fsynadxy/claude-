/* 本地存储：优先 IndexedDB（容量大，适合几千条回答和导入的聊天记录），失败时退回 localStorage。
 * 所有数据只存在你自己的浏览器里。
 */
const Store = (() => {
  const DB = 'self-distill';
  const OS = 'kv';
  let dbp = null;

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

  async function get(key) {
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

  async function set(key, val) {
    try {
      const db = await open();
      await new Promise((resolve, reject) => {
        const tx = db.transaction(OS, 'readwrite');
        tx.objectStore(OS).put(val, key);
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error);
      });
    } catch {
      localStorage.setItem(DB + ':' + key, JSON.stringify(val));
    }
  }

  async function del(key) {
    try {
      const db = await open();
      await new Promise((resolve) => {
        const tx = db.transaction(OS, 'readwrite');
        tx.objectStore(OS).delete(key);
        tx.oncomplete = resolve;
        tx.onerror = resolve;
      });
    } catch { /* ignore */ }
    try { localStorage.removeItem(DB + ':' + key); } catch { /* ignore */ }
  }

  return { get, set, del };
})();
