/* 运行环境检测：在 claude.ai（含 Claude 手机 App）里打开时，页面可以免 Key 调用 Claude、把数据存进你的 claude.ai 账号。
 * 在普通浏览器 / GitHub Pages / 本地打开时，这些能力不存在，走 API Key + 浏览器本地存储。
 */
const IN_CLAUDE = !!(window.claude && typeof window.claude.use === 'function');

const Cap = (() => {
  const memo = {};
  return (name) => {
    if (!IN_CLAUDE) return Promise.resolve(null);
    if (!memo[name]) memo[name] = Promise.resolve().then(() => window.claude.use(name)).catch(() => null);
    return memo[name];
  };
})();
