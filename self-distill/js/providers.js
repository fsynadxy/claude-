/* 模型服务商适配：OpenAI 兼容协议（OpenAI / DeepSeek / Kimi / 智谱 / 通义 / 豆包 / 硅基流动 / OpenRouter / xAI / Ollama / 自定义）、
 * Anthropic Claude 原生 Messages API、Google Gemini 原生 API。全部流式输出。
 * 模型名只是建议值，可以手填，也可以点「拉取模型列表」从服务商实时获取。
 */
const PROVIDERS = {
  claudeai:    { name: 'Claude（claude.ai 内置，免 Key）', kind: 'claudeai', base: 'claude.ai', models: ['default', 'quick', 'complex'], noKey: true, builtin: true,
                 hint: '直接用你自己的 claude.ai 账号，不需要 API Key，消耗的是你 Claude 套餐的用量。模型档位：default 均衡（会先想几秒再回），quick 最快，complex 最强最慢。第一次使用时会弹窗请你允许。' },
  openai:      { name: 'OpenAI', kind: 'openai', official: true, base: 'https://api.openai.com/v1', models: ['gpt-5', 'gpt-5-mini', 'gpt-4.1'] },
  anthropic:   { name: 'Anthropic Claude', kind: 'anthropic', base: 'https://api.anthropic.com', models: ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'claude-fable-5-2'] },
  gemini:      { name: 'Google Gemini', kind: 'gemini', base: 'https://generativelanguage.googleapis.com/v1beta', models: ['gemini-2.5-pro', 'gemini-2.5-flash'] },
  deepseek:    { name: 'DeepSeek 深度求索', kind: 'openai', base: 'https://api.deepseek.com', models: ['deepseek-chat', 'deepseek-reasoner'] },
  moonshot:    { name: 'Kimi（月之暗面）', kind: 'openai', base: 'https://api.moonshot.cn/v1', models: ['kimi-k2-turbo-preview', 'kimi-latest', 'moonshot-v1-128k'] },
  zhipu:       { name: '智谱 GLM', kind: 'openai', base: 'https://open.bigmodel.cn/api/paas/v4', models: ['glm-4.6', 'glm-4.5-air', 'glm-4-flash'] },
  qwen:        { name: '通义千问（阿里云百炼）', kind: 'openai', base: 'https://dashscope.aliyuncs.com/compatible-mode/v1', models: ['qwen-max', 'qwen-plus', 'qwen-turbo'] },
  doubao:      { name: '豆包（火山方舟）', kind: 'openai', base: 'https://ark.cn-beijing.volces.com/api/v3', models: [], hint: '模型处填写方舟控制台里的模型 ID 或推理接入点 ID（ep-xxxx）' },
  siliconflow: { name: '硅基流动 SiliconFlow', kind: 'openai', base: 'https://api.siliconflow.cn/v1', models: ['deepseek-ai/DeepSeek-V3', 'Qwen/Qwen2.5-72B-Instruct'] },
  openrouter:  { name: 'OpenRouter', kind: 'openai', base: 'https://openrouter.ai/api/v1', models: [], hint: '模型名形如 openai/gpt-5、google/gemini-2.5-pro，建议点「拉取模型列表」' },
  xai:         { name: 'xAI Grok', kind: 'openai', base: 'https://api.x.ai/v1', models: ['grok-4'] },
  ollama:      { name: 'Ollama（本地模型）', kind: 'openai', base: 'http://localhost:11434/v1', models: ['qwen3:8b', 'llama3.1'], noKey: true, hint: '本地运行无需 Key；网页直连需设置环境变量 OLLAMA_ORIGINS=*，或开启本地代理' },
  custom:      { name: '自定义（OpenAI 兼容接口）', kind: 'openai', base: '', models: [], hint: '填任意兼容 /chat/completions 的地址，例如中转站、LM Studio、vLLM' },
};

const LLM = (() => {
  const ANTHROPIC_VERSION = '2026-10-21';

  class LLMError extends Error {
    constructor(msg, status, raw) { super(msg); this.status = status; this.raw = raw; }
  }

  function prov(s) { return PROVIDERS[s.provider] || PROVIDERS.custom; }
  function baseOf(s) { return (s.base || prov(s).base || '').replace(/\/+$/, ''); }

  async function send(s, url, init) {
    let target = url;
    let opts = { ...init };
    if (s.useProxy) {
      target = s.proxyUrl || '/proxy';
      opts.headers = { ...(init.headers || {}), 'x-target-url': url };
    }
    try {
      return await fetch(target, opts);
    } catch (e) {
      if (e.name === 'AbortError') throw e;
      const hint = s.useProxy
        ? '连不上本地代理。请确认已用 node server.js 启动，并通过 http://localhost:8787 打开本页面。'
        : '请求被浏览器拦截或网络不通。多数情况是该服务商不允许网页直接调用（CORS）：请在「设置」里开启本地代理，并用 node server.js 启动本项目。也可能是需要科学上网或地址填错。';
      throw new LLMError(hint + `（${e.message}）`, 0);
    }
  }

  async function failFrom(resp) {
    const text = await resp.text().catch(() => '');
    let msg = text;
    try {
      const j = JSON.parse(text);
      const e = Array.isArray(j) ? j[0]?.error : j.error;
      msg = (e && (e.message || (typeof e === 'string' ? e : JSON.stringify(e)))) || j.message || j.msg || text;
    } catch { /* not json */ }
    const tip = resp.status === 401 || resp.status === 403 ? '（Key 无效、没有权限，或该 Key 不属于这个服务商）'
      : resp.status === 404 ? '（地址或模型名不对）'
      : resp.status === 429 ? '（请求太频繁或额度用完了）' : '';
    return new LLMError(`HTTP ${resp.status}${tip}：${String(msg).slice(0, 400)}`, resp.status, text);
  }

  async function* lines(resp) {
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i).replace(/\r$/, '');
        buf = buf.slice(i + 1);
        yield line;
      }
    }
    buf += dec.decode();
    if (buf) yield buf;
  }

  async function* sseData(resp) {
    for await (const line of lines(resp)) {
      if (!line.startsWith('data:')) continue;
      const payload = line.slice(5).trim();
      if (!payload) continue;
      if (payload === '[DONE]') return;
      try { yield JSON.parse(payload); } catch { /* 忽略心跳等非 JSON 行 */ }
    }
  }

  /* 合并相邻同角色消息，并保证第一条是 user（Claude / Gemini 要求） */
  function normTurns(messages) {
    const out = [];
    for (const m of messages) {
      if (!m.content) continue;
      const last = out[out.length - 1];
      if (last && last.role === m.role) last.content += '\n\n' + m.content;
      else out.push({ role: m.role, content: m.content });
    }
    while (out.length && out[0].role !== 'user') out.shift();
    return out;
  }

  function claudeVersion(model) {
    const m = /claude-(?:fable|mythos|opus|sonnet|haiku)-(\d+)(?:-(\d+))?/.exec(model || '');
    return m ? Number(m[1]) + (m[2] && m[2].length <= 2 ? Number(m[2]) / 10 : 0) : 0;
  }
  const supportsEffort = (model) => claudeVersion(model) >= 4.6;
  const supportsFallback = (model) => /claude-(fable-5|mythos-5|opus-5|sonnet-5-5)/.test(model || '');

  /* ---------- OpenAI 兼容 ---------- */
  async function openaiChat(s, o) {
    const p = prov(s);
    const maxOut = Number(s.maxOut) || 8192;
    let maxTokens = p.official ? (o.size === 'long' ? 32000 : 8000) : Math.min(o.size === 'long' ? maxOut : 4096, maxOut);
    let useTemp = !p.official && o.temperature != null;
    for (let attempt = 0; attempt < 3; attempt++) {
      const body = {
        model: s.model,
        messages: [...(o.system ? [{ role: 'system', content: o.system }] : []), ...o.messages],
        stream: true,
      };
      if (p.official) body.max_completion_tokens = maxTokens;
      else body.max_tokens = maxTokens;
      if (useTemp) body.temperature = o.temperature;
      const headers = { 'Content-Type': 'application/json' };
      if (s.key) headers.Authorization = 'Bearer ' + s.key;
      const resp = await send(s, baseOf(s) + '/chat/completions', { method: 'POST', headers, body: JSON.stringify(body), signal: o.signal });
      if (!resp.ok) {
        const err = await failFrom(resp);
        if (resp.status === 400 && /max_(completion_)?tokens|max.?tokens|maximum|exceed|too large|range/i.test(err.raw) && maxTokens > 4096) { maxTokens = 4096; continue; }
        if (resp.status === 400 && /temperature/i.test(err.raw) && useTemp) { useTemp = false; continue; }
        throw err;
      }
      const ct = resp.headers.get('content-type') || '';
      if (ct.includes('application/json')) {
        const j = await resp.json();
        const t = j.choices?.[0]?.message?.content || '';
        o.onDelta?.(t, t);
        return t;
      }
      let text = '';
      for await (const ev of sseData(resp)) {
        if (ev.error) throw new LLMError(ev.error.message || JSON.stringify(ev.error));
        const d = ev.choices?.[0]?.delta?.content;
        if (d) { text += d; o.onDelta?.(d, text); }
      }
      return text;
    }
    throw new LLMError('请求多次失败');
  }

  /* ---------- Anthropic Claude ---------- */
  async function anthropicChat(s, o) {
    let effort = o.effort && supportsEffort(s.model) ? o.effort : null;
    let fallback = supportsFallback(s.model);
    for (let attempt = 0; attempt < 3; attempt++) {
      const headers = {
        'content-type': 'application/json',
        'x-api-key': s.key,
        'anthropic-version': ANTHROPIC_VERSION,
        'anthropic-dangerous-direct-browser-access': 'true',
      };
      const body = {
        model: s.model,
        max_tokens: o.size === 'long' ? 32000 : 16000,
        messages: normTurns(o.messages),
        stream: true,
      };
      if (o.system) body.system = o.system;
      if (effort) body.output_config = { effort };
      if (fallback) {
        headers['anthropic-beta'] = 'server-side-fallback-2026-07-01';
        body.fallbacks = 'default';
      }
      const resp = await send(s, baseOf(s) + '/v1/messages', { method: 'POST', headers, body: JSON.stringify(body), signal: o.signal });
      if (!resp.ok) {
        const err = await failFrom(resp);
        if (resp.status === 400 && fallback && /fallback|beta/i.test(err.raw)) { fallback = false; continue; }
        if (resp.status === 400 && effort && /effort|output_config/i.test(err.raw)) { effort = null; continue; }
        throw err;
      }
      let text = '';
      let stop = '';
      for await (const ev of sseData(resp)) {
        if (ev.type === 'content_block_delta' && ev.delta?.type === 'text_delta') {
          text += ev.delta.text;
          o.onDelta?.(ev.delta.text, text);
        } else if (ev.type === 'message_delta' && ev.delta?.stop_reason) {
          stop = ev.delta.stop_reason;
        } else if (ev.type === 'error') {
          throw new LLMError(ev.error?.message || '流式输出出错');
        }
      }
      if (stop === 'refusal' && !text.trim()) throw new LLMError('模型出于安全策略拒绝了这次请求，可以换个说法或换个模型试试。');
      return text;
    }
    throw new LLMError('请求多次失败');
  }

  /* ---------- claude.ai 内置（只在 claude.ai 里打开时可用） ---------- */
  const SAMPLE_ERR = {
    not_granted: '你没有允许这个页面使用 Claude。刷新页面后再点一次，在弹窗里选允许。',
    sampling_disabled: '你的账号或组织没有开放这个功能。',
    not_declared: '页面没有声明使用 Claude 的权限。',
    rate_limited: '用得太快了，或者 Claude 套餐的用量到上限了，稍等一会儿再试。',
    session_expired: '登录过期了，请重新登录 claude.ai。',
    prompt_too_large: '一次发送的内容太长了。去「设置 → 高级设置」把“单次分析最多多少字”调小（比如 30000）。',
    refused: 'Claude 拒绝了这次请求，换个说法试试。',
    empty_completion: 'Claude 没有返回内容，再试一次。',
    upstream_error: '连接 Claude 时出错了，再试一次。',
  };
  async function claudeaiChat(s, o) {
    const sample = await Cap('sample');
    if (!sample) throw new LLMError('只有在 claude.ai 或 Claude App 里打开本页时，才能使用内置 Claude。');
    const turns = normTurns(o.messages);
    // 系统提示并进第一条用户消息里，避免出现连续两条用户消息
    const input = o.system ? normTurns([{ role: 'user', content: o.system }, ...turns]) : turns;
    const tier = o.size === 'long' ? 'complex' : (['default', 'quick', 'complex'].includes(s.model) ? s.model : 'default');
    try {
      const r = await sample(input, {
        modelTier: tier,
        cache: false,
        signal: o.signal,
        onText: ({ text, delta }) => o.onDelta?.(delta, text),
      });
      return r.text;
    } catch (e) {
      if (e && e.code === 'cancelled') { const err = new Error('已停止'); err.name = 'AbortError'; throw err; }
      const msg = (e && SAMPLE_ERR[e.code]) || `调用 Claude 出错（${e?.code || e?.message || e}）`;
      throw new LLMError(msg);
    }
  }

  /* ---------- Google Gemini ---------- */
  async function geminiChat(s, o) {
    const model = (s.model || '').replace(/^models\//, '');
    const body = {
      contents: normTurns(o.messages).map((m) => ({ role: m.role === 'assistant' ? 'model' : 'user', parts: [{ text: m.content }] })),
      generationConfig: { maxOutputTokens: o.size === 'long' ? 32768 : 8192 },
    };
    if (o.temperature != null) body.generationConfig.temperature = o.temperature;
    if (o.system) body.systemInstruction = { parts: [{ text: o.system }] };
    const resp = await send(s, `${baseOf(s)}/models/${model}:streamGenerateContent?alt=sse`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'x-goog-api-key': s.key },
      body: JSON.stringify(body),
      signal: o.signal,
    });
    if (!resp.ok) throw await failFrom(resp);
    let text = '';
    let blocked = '';
    for await (const ev of sseData(resp)) {
      if (ev.error) throw new LLMError(ev.error.message || JSON.stringify(ev.error));
      if (ev.promptFeedback?.blockReason) blocked = ev.promptFeedback.blockReason;
      const c = ev.candidates?.[0];
      for (const part of c?.content?.parts || []) {
        if (part.text && !part.thought) { text += part.text; o.onDelta?.(part.text, text); }
      }
      if (c?.finishReason && /SAFETY|PROHIBITED|BLOCK/.test(c.finishReason)) blocked = c.finishReason;
    }
    if (!text.trim() && blocked) throw new LLMError('Gemini 拦截了这次请求（' + blocked + '）');
    return text;
  }

  /**
   * 统一入口。
   * o = { system, messages:[{role:'user'|'assistant', content}], size:'short'|'long', temperature, effort, onDelta(delta, full), signal }
   */
  async function chat(s, o) {
    if (prov(s).kind === 'claudeai') return claudeaiChat(s, o);
    if (!s.model) throw new LLMError('还没有填写模型名称（设置 → 模型）');
    if (!s.key && !prov(s).noKey && s.provider !== 'custom') throw new LLMError('还没有填写 API Key（设置 → API Key）');
    if (!baseOf(s)) throw new LLMError('还没有填写接口地址（设置 → 接口地址）');
    const kind = prov(s).kind;
    if (kind === 'anthropic') return anthropicChat(s, o);
    if (kind === 'gemini') return geminiChat(s, o);
    return openaiChat(s, o);
  }

  async function listModels(s) {
    const kind = prov(s).kind;
    if (kind === 'claudeai') return PROVIDERS.claudeai.models.slice();
    let resp;
    if (kind === 'anthropic') {
      resp = await send(s, baseOf(s) + '/v1/models?limit=100', {
        headers: { 'x-api-key': s.key, 'anthropic-version': ANTHROPIC_VERSION, 'anthropic-dangerous-direct-browser-access': 'true' },
      });
    } else if (kind === 'gemini') {
      resp = await send(s, baseOf(s) + '/models?pageSize=200', { headers: { 'x-goog-api-key': s.key } });
    } else {
      resp = await send(s, baseOf(s) + '/models', { headers: s.key ? { Authorization: 'Bearer ' + s.key } : {} });
    }
    if (!resp.ok) throw await failFrom(resp);
    const j = await resp.json();
    if (kind === 'gemini') {
      return (j.models || [])
        .filter((m) => (m.supportedGenerationMethods || []).includes('generateContent'))
        .map((m) => m.name.replace(/^models\//, ''));
    }
    return (j.data || j.models || []).map((m) => m.id || m.name).filter(Boolean).sort();
  }

  return { chat, listModels, LLMError };
})();
