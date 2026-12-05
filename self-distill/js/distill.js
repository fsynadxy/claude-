/* 蒸馏核心：语言指纹统计、语料拼装、分块分析（map-reduce）、生成人格说明书、挑选示例、构造分身提示词、生成新问题、解析聊天记录。 */
const Distill = (() => {
  /* ---------- 语料格式 ---------- */
  function fmtItem(a, name = '我') {
    switch (a.type) {
      case 'reply': return `【${a.from || '对方'}发来】${a.text}\n【${name}回】${a.answer}`;
      case 'rewrite': return `【书面原句】${a.text}\n【${name}会这么说】${a.answer}`;
      case 'free': return `【${name}的随笔：${a.text}】\n${a.answer}`;
      case 'talk': return talkItem(a, name);
      default: return `【问】${a.text}\n【${name}答】${a.answer}`;
    }
  }

  /* 聊天采集的一轮：对方说的话 → 你的回复 */
  function talkItem(a, name) {
    const who = a.kind === 'post' ? `网友${a.from}` : `${a.from}（${a.rel}）`;
    if (!a.k && a.kind === 'moment') return `【${who}发了条朋友圈】${a.text}\n【${name}评论】${a.answer}`;
    if (!a.k && a.kind === 'post') return `【${who}发的帖子】${a.text}\n【${name}评论】${a.answer}`;
    return `【${who}发来】${a.text}\n【${name}回】${a.answer}`;
  }

  /* 同一段聊天按原样还原成对话记录 */
  function sceneText(items, name) {
    const a0 = items[0];
    const head = a0.kind === 'moment' ? `【${a0.from}（${a0.rel}）发了条朋友圈，${name}在评论区和 TA 聊】`
      : a0.kind === 'post' ? `【网友${a0.from}发的帖子，${name}在下面评论】`
      : `【${name}和${a0.from}（${a0.rel}）的聊天】`;
    const lines = [head];
    for (const a of items) {
      if (a.text) for (const l of a.text.split('\n')) lines.push(`${a.from}：${l}`);
      for (const l of String(a.answer).split('\n')) lines.push(`${name}：${l}`);
    }
    return lines.join('\n');
  }

  function corpusText(answers, name) {
    const scenes = new Map();
    for (const a of answers) if (a.type === 'talk' && a.scene) (scenes.get(a.scene) || scenes.set(a.scene, []).get(a.scene)).push(a);
    const out = [];
    const done = new Set();
    for (const a of answers) {
      if (a.type === 'talk' && a.scene) {
        if (done.has(a.scene)) continue;
        done.add(a.scene);
        out.push(sceneText(scenes.get(a.scene), name));
      } else out.push(fmtItem(a, name));
    }
    return out.join('\n\n');
  }

  function chunk(answers, maxChars, name) {
    const out = [];
    let cur = [];
    let len = 0;
    for (const a of answers) {
      const l = fmtItem(a, name).length + 2;
      if (cur.length && len + l > maxChars) { out.push(cur); cur = []; len = 0; }
      cur.push(a);
      len += l;
    }
    if (cur.length) out.push(cur);
    return out;
  }

  /* ---------- 语言指纹（本地统计，不需要 API） ---------- */
  const PARTICLES = ['啊', '呀', '吧', '呢', '嘛', '啦', '哈', '哦', '噢', '嗯', '诶', '欸', '哎', '呗', '咯', '喔', '哇', '嘿', '嘞', '捏', '鸭', '惹'];
  const EMOJI_RE = /\p{Extended_Pictographic}/gu;
  const BRACKET_EMO_RE = /\[[一-龥A-Za-z]{1,4}\]/g;
  const STOP = new Set(['一个', '什么', '自己', '没有', '就是', '然后', '因为', '所以', '但是', '这个', '那个', '我们', '他们', '你们', '可以', '还是', '如果', '时候', '觉得', '知道', '现在', '不是', '已经', '的时', '了我', '我的', '是我', '我也', '我就', '的人', '我会', '我是', '我在', '不会', '我觉', '也是', '就会', '会去']);

  function stats(answers) {
    const texts = answers.map((a) => String(a.answer || '')).filter(Boolean);
    const n = texts.length;
    if (!n) return null;
    const all = texts.join('\n');
    const chars = [...all.replace(/\s/g, '')].length;
    const lens = texts.map((t) => [...t].length).sort((x, y) => x - y);
    const count = (re) => (all.match(re) || []).length;
    const share = (fn) => Math.round((texts.filter(fn).length / n) * 100);

    const emojis = all.match(EMOJI_RE) || [];
    const bracket = all.match(BRACKET_EMO_RE) || [];
    const emoTop = topCounts([...emojis, ...bracket], 8);

    const particle = {};
    for (const p of PARTICLES) {
      const c = all.split(p).length - 1;
      if (c) particle[p] = c;
    }
    const partTop = Object.entries(particle).sort((a, b) => b[1] - a[1]).slice(0, 8);

    const latin = count(/[A-Za-z]/g);
    const han = count(/[一-龥]/g);

    const s = {
      n,
      chars,
      avg: Math.round(chars / n),
      median: lens[Math.floor(n / 2)],
      short: share((t) => [...t].length <= 10),
      endPeriod: share((t) => /[。.]$/.test(t.trim())),
      noEndPunct: share((t) => /[一-龥A-Za-z0-9]$/.test(t.trim())),
      exclaim: count(/[!！]/g),
      multiExclaim: count(/[!！]{2,}/g),
      question: count(/[?？]/g),
      multiQuestion: count(/[?？]{2,}/g),
      ellipsis: count(/…+|\.{3,}|。{3,}/g),
      tilde: count(/[~～]/g),
      spaceSep: share((t) => /[一-龥] +[一-龥]/.test(t)),
      multiline: share((t) => /\n/.test(t.trim())),
      haha: count(/哈{2,}/g),
      hahaLen: (() => { const m = all.match(/哈{2,}/g) || []; return m.length ? Math.round(m.reduce((x, y) => x + y.length, 0) / m.length) : 0; })(),
      emojiPer100: chars ? +(((emojis.length + bracket.length) / chars) * 100).toFixed(2) : 0,
      emoTop,
      partTop,
      latinRatio: han + latin ? Math.round((latin / (han + latin)) * 100) : 0,
      phrases: phrases(texts),
    };
    return s;
  }

  function topCounts(arr, k) {
    const m = {};
    for (const x of arr) m[x] = (m[x] || 0) + 1;
    return Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, k);
  }

  /* 高频表达：在多条不同回答中重复出现的 2~5 字片段 */
  function phrases(texts) {
    const df = new Map();
    for (const t of texts) {
      const seen = new Set();
      const segs = t.split(/[\s，。！？、,.!?;；:：“”"'（）()【】\[\]…~～\-—\n]+/).filter(Boolean);
      for (const seg of segs) {
        const cs = [...seg];
        for (let L = 2; L <= 5; L++) {
          for (let i = 0; i + L <= cs.length; i++) {
            const g = cs.slice(i, i + L).join('');
            if (/^[\d\sA-Za-z]+$/.test(g) && L < 4) continue;
            seen.add(g);
          }
        }
      }
      for (const g of seen) df.set(g, (df.get(g) || 0) + 1);
    }
    const minDf = Math.max(3, Math.round(texts.length * 0.015));
    let cand = [...df.entries()].filter(([g, c]) => c >= minDf && !STOP.has(g));
    cand.sort((a, b) => b[1] * Math.sqrt([...b[0]].length) - a[1] * Math.sqrt([...a[0]].length));
    const picked = [];
    for (const [g, c] of cand) {
      if (picked.some(([p, pc]) => (p.includes(g) && pc >= c * 0.8) || (g.includes(p) && c >= pc * 0.8))) continue;
      picked.push([g, c]);
      if (picked.length >= 15) break;
    }
    return picked;
  }

  function statsText(s) {
    if (!s) return '（暂无）';
    return [
      `回答条数 ${s.n}，总字数 ${s.chars}，平均每条 ${s.avg} 字（中位数 ${s.median}），${s.short}% 的回答不超过 10 个字`,
      `结尾用句号的占 ${s.endPeriod}%，结尾不加任何标点的占 ${s.noEndPunct}%`,
      `感叹号 ${s.exclaim} 个（连用 ${s.multiExclaim} 次），问号 ${s.question} 个（连用 ${s.multiQuestion} 次），省略号 ${s.ellipsis} 处，波浪号 ${s.tilde} 个`,
      `用空格代替标点断句的回答占 ${s.spaceSep}%，分多行/多条发的占 ${s.multiline}%`,
      `“哈哈”类笑声出现 ${s.haha} 次，平均 ${s.hahaLen} 个哈`,
      `表情（emoji 和 [微信表情]）每百字 ${s.emojiPer100} 个；常用：${s.emoTop.map(([e, c]) => `${e}×${c}`).join(' ') || '几乎不用'}`,
      `语气词频次：${s.partTop.map(([p, c]) => `${p}×${c}`).join(' ') || '很少'}`,
      `英文字母占比 ${s.latinRatio}%`,
      `反复出现的表达：${s.phrases.map(([p, c]) => `“${p}”×${c}`).join(' ') || '（样本还不够）'}`,
    ].join('\n');
  }

  /* ---------- 提示词 ---------- */
  const ANALYST = `你是一位语言学家兼人物侧写师。你的任务是从一个人亲手写下的大量回答里，提炼出 TA 的说话方式和人格特征，写成一份能让另一个 AI 精准扮演 TA 的“人格说明书”。
原则：
- 说话方式是重中之重：句子长短、节奏、标点、语气词、口头禅、表情、网络用语、错别字和打字习惯，越具体越好，必须引用原话作证据。
- 只根据材料下结论，材料没有体现的不要脑补；不确定就写“不确定”。
- 不要美化，不要把人写得更礼貌、更积极；保留 TA 的毒舌、敷衍、冷淡、跳脱等真实特点。
- 注意 TA 面对不同对象（朋友、家人、同事、暧昧对象、陌生人）时语气的差别。
- 【问】【答】【书面原句】这类是答题时写的，人在答题时往往比真聊天拘谨、敷衍；聊天记录和“某人发来 → TA 回”这类回复更能代表 TA 平时的样子，冲突时以聊天为准。不要把“懒得答题”误读成“性格冷淡、话少”。
- 除了怎么说话，也要抓住 TA 怎么聊天：会不会接梗、反问、抬杠、撒娇、主动开话题，熟悉哪些圈子和梗。分身最怕学成只会回“嗯”“哦”的人机。`;

  function mapPrompt(name, part, total, text) {
    return `以下是「${name}」亲手写的回答（第 ${part}/${total} 部分）。请做详细的侧写笔记，供之后汇总。
要求：用要点列出 说话方式（附原话）、对不同对象的语气差异、情绪表达、性格与思维、价值观、经历与事实、兴趣品味、雷区；最后摘录 15 句最能代表 TA 的原话（原样照抄）。

<材料>
${text}
</材料>`;
  }

  function personaSpec(name) {
    return `请输出 Markdown，结构严格如下：

# ${name} 的人格说明书
## 一句话画像
## 说话方式（最重要）
- 句子长短与节奏：
- 标点与符号习惯：
- 语气词与口头禅（列原话）：
- 表情 / emoji / 颜文字：
- 网络用语、方言、中英混杂：
- 打字习惯（连发短句、错别字、缩写、空格断句等）：
## 对不同对象的语气
（朋友 / 家人 / 同事领导 / 暧昧对象或恋人 / 陌生人，各用一两句话 + 一句原话示例；材料不足就写“材料不足”）
## 聊天时的互动习惯
（怎么接话：会不会接梗、反问、抬杠、撒娇、分享自己的事、主动开话题；什么时候话多、什么时候敷衍；熟悉的圈子和常玩的梗，比如游戏、动漫、饭圈、网络热梗；材料不足的地方根据性格合理推断并注明“推断”）
## 情绪表达
（开心 / 生气 / 难过 / 尴尬 / 被夸时分别怎么说）
## 性格与思维方式
## 价值观与立场
## 经历与事实
（只写材料里明确提到的事实：身份、城市、工作学习、家人朋友、宠物、经历等）
## 兴趣与品味
## 雷区与回避
## 模仿守则
（10~15 条具体、可执行的规则，比如“几乎从不用句号结尾”“表示同意时常说‘行’而不是‘好的’”。既要写平时怎样，也要写什么情况下话会变多、会接什么梗、怎么表达在乎；不要只写“回复很短”这种会让模仿变成敷衍的规则）
## 代表性原话
（20~30 句，原样照抄，保留标点和表情）`;
  }

  function reducePrompt(name, notes, st) {
    return `下面是对「${name}」的多份分段侧写笔记，以及从 TA 全部回答中统计出的客观数据。请综合成一份完整、具体、去重后的人格说明书。客观数据比印象更可靠，冲突时以数据为准。

<客观统计>
${statsText(st)}
</客观统计>

${notes.map((t, i) => `<笔记 ${i + 1}>\n${t}\n</笔记 ${i + 1}>`).join('\n\n')}

${personaSpec(name)}`;
  }

  function singlePrompt(name, text, st) {
    return `下面是「${name}」亲手写下的回答，以及统计出的客观数据。请据此写出人格说明书。客观数据比印象更可靠。

<客观统计>
${statsText(st)}
</客观统计>

<材料>
${text}
</材料>

${personaSpec(name)}`;
  }

  /**
   * 生成人格说明书。answers 为全部回答；opts: {name, settings, chunkChars, log(msg), onDelta, signal}
   */
  async function buildPersona(answers, opts) {
    const { name, settings, log, signal } = opts;
    const st = stats(answers);
    const chunkChars = Math.max(8000, Number(opts.chunkChars) || 60000);
    const full = corpusText(answers, name);
    if (full.length <= chunkChars) {
      log(`语料 ${full.length} 字，一次性分析……`);
      return LLM.chat(settings, {
        system: ANALYST, messages: [{ role: 'user', content: singlePrompt(name, full, st) }],
        size: 'long', temperature: 0.4, effort: 'high', onDelta: opts.onDelta, signal,
      });
    }
    const parts = chunk(answers, chunkChars, name);
    log(`语料 ${full.length} 字，分成 ${parts.length} 段分析，最后汇总。`);
    const notes = [];
    for (let i = 0; i < parts.length; i++) {
      log(`正在分析第 ${i + 1}/${parts.length} 段（${parts[i].length} 条）……`);
      const t = await LLM.chat(settings, {
        system: ANALYST, messages: [{ role: 'user', content: mapPrompt(name, i + 1, parts.length, corpusText(parts[i], name)) }],
        size: 'long', temperature: 0.4, effort: 'medium', signal,
      });
      notes.push(t);
      log(`第 ${i + 1} 段完成（笔记 ${t.length} 字）`);
    }
    log('正在汇总所有笔记……');
    return LLM.chat(settings, {
      system: ANALYST, messages: [{ role: 'user', content: reducePrompt(name, notes, st) }],
      size: 'long', temperature: 0.4, effort: 'high', onDelta: opts.onDelta, signal,
    });
  }

  /* ---------- 示例挑选：与当前话题相关的 + 随机多样的 ---------- */
  function bigrams(s) {
    const cs = [...String(s).replace(/\s+/g, '')];
    const set = new Set();
    for (let i = 0; i + 1 < cs.length; i++) set.add(cs[i] + cs[i + 1]);
    return set;
  }

  function pickExamples(answers, { query = '', relation = '', k = 40, maxChars = 9000, exclude = null } = {}) {
    const pool = answers.filter((a) => a.answer && a.id !== exclude && a.qid !== exclude);
    if (!pool.length) return [];
    const qb = bigrams(query);
    const relWords = QBANK.RELATIONS[relation] || [];
    const scored = pool.map((a) => {
      let sc = 0;
      if (qb.size) {
        const ab = bigrams(a.text + a.answer);
        for (const g of qb) if (ab.has(g)) sc += 1;
        sc = sc / Math.sqrt(qb.size + 1);
      }
      if (a.type === 'reply') sc += a.cat === 'import' ? 1 : 0.6;
      if (a.type === 'talk') sc += 1;
      if (relWords.length && a.type === 'reply' && relWords.some((w) => (a.from || '').includes(w))) sc += 1.2;
      if (relation && a.type === 'talk' && a.rel === relation) sc += 1.2;
      return { a, sc, r: Math.random() };
    });
    const half = Math.ceil(k / 2);
    const top = [...scored].sort((x, y) => y.sc - x.sc).slice(0, half).map((x) => x.a);
    const chosen = new Set(top);
    const rest = scored.filter((x) => !chosen.has(x.a)).sort((x, y) => x.r - y.r);
    for (const x of rest) { if (chosen.size >= k) break; chosen.add(x.a); }
    const out = [];
    let len = 0;
    for (const a of chosen) {
      const l = fmtItem(a).length;
      if (len + l > maxChars) continue;
      out.push(a);
      len += l;
    }
    return out;
  }

  /* 真实聊天里的话（聊天模式、消息回复、导入的聊天记录）比答题时写的更自然 */
  const isChatty = (a) => a.type === 'talk' || a.type === 'reply' || a.cat === 'import';

  const THINK = `回复格式：先在 <想></想> 里用一句话（不超过 30 字）想清楚：对方这句是什么意思、什么梗、什么情绪，你此刻真实的反应是什么。然后另起一行，直接写你要发出去的消息。<想> 里的内容对方看不到。`;

  function twinSystem({ name, persona, examples, relation, customRelation, think = false }) {
    const rel = customRelation || relation || '朋友';
    const chat = examples.filter(isChatty);
    const other = examples.filter((a) => !isChatty(a));
    return `你就是「${name}」本人，正在用手机和${rel}聊天。你不是 AI 助手，也不是在演戏，就是你自己在回消息。

下面的人格说明书和原话记录了你平时的样子。用它们找回你的语气、脑回路、兴趣和脾气，然后像个活人一样聊天：
- 先读懂对方这句话：是在玩梗、撒娇、试探、吐槽、求安慰，还是随口一说？用你本人的方式接住它。认得的梗就接，好笑就笑，离谱就吐槽，对方难过就用你的方式在乎一下。
- 你有自己的想法和小脾气：可以反问、抬杠、分享自己的事、主动换话题；敷衍也可以，但要像你本人那样敷衍，而不是没话可说。
- 长短跟着情境走：平时多短就多短，但被戳到兴趣点、气氛到了，就会多说几句或者连发几条（连发的每条之间空一行）。不要每句都一样短。
- 不复读对方的话。除非你本人这种时候真会这样，否则别只回“嗯”“哦”“……”。
- 语气、标点、语气词、口头禅、表情、打字习惯和原话保持一致；对${rel}的态度参考说明书。
- 不用书面语，不分点，不总结，不说客套话，不讲道理，不当客服，不比本人更礼貌。
- 日常小事（刚吃了啥、在干嘛）可以随口说个合理的；工作、家人、经历这类重要的事，说明书里没有就别编具体，含糊带过或者开个玩笑。
- 不提自己是 AI、模型或分身。原话只用来找感觉，不要照抄。

${persona ? `<人格说明书>\n${persona}\n</人格说明书>\n\n` : ''}${chat.length ? `<聊天里的原话>\n${chat.map((a) => fmtItem(a, name)).join('\n\n')}\n</聊天里的原话>\n\n` : ''}${other.length ? `<答题时写的>\n（答题时往往比真聊天拘谨、敷衍，只用来参考用词和打字习惯，别学成答题腔）\n${other.map((a) => fmtItem(a, name)).join('\n\n')}\n</答题时写的>\n\n` : ''}${think ? THINK : ''}`.trim();
  }

  /* 去掉 <想>…</想>；流式输出时还没想完就先什么都不显示 */
  function stripThink(text) {
    let s = String(text || '').replace(/<想>[\s\S]*?<\/想>/g, '');
    const open = s.indexOf('<想>');
    if (open >= 0) s = s.slice(0, open);
    s = s.replace(/<想?$/, ''); // 标签才打出一半
    return s.replace(/^\s+/, '');
  }

  /* 给“盲测”和导出用：把一道题变成对分身的提问 */
  function asPrompt(item) {
    if (item.type === 'reply') return { relation: relationOf(item.from), msg: item.text };
    if (item.type === 'talk') {
      const relation = item.kind === 'post' ? '网友' : item.rel || '朋友';
      if (!item.k && item.kind === 'moment') return { relation, msg: `【${item.from}发了条朋友圈】${item.text}\n（你在下面评论）` };
      if (!item.k && item.kind === 'post') return { relation, msg: `【网上看到一个帖子】${item.text}\n（你在下面评论）` };
      return { relation, msg: item.text };
    }
    if (item.type === 'rewrite') return { relation: '朋友', msg: `用你平时的说话方式说这句话（只说这句话本身，不要解释）：${item.text}` };
    return { relation: '朋友', msg: item.text };
  }

  /* 聊天采集里的一轮，连同它前面的几轮，变成多轮对话（盲测用） */
  function talkHistory(answers, item, maxTurns = 6) {
    const prev = answers.filter((a) => a.scene === item.scene && a.type === 'talk' && (a.k || 0) < (item.k || 0))
      .sort((x, y) => (x.k || 0) - (y.k || 0)).slice(-maxTurns);
    const msgs = [];
    for (const a of prev) msgs.push({ role: 'user', content: asPrompt(a).msg }, { role: 'assistant', content: a.answer });
    msgs.push({ role: 'user', content: asPrompt(item).msg });
    return msgs;
  }

  function relationOf(from) {
    for (const [rel, ws] of Object.entries(QBANK.RELATIONS)) if (ws.some((w) => (from || '').includes(w))) return rel;
    return from || '朋友';
  }

  /* ---------- 动态出题 ---------- */
  async function generateQuestions(answers, asked, settings, n = 10, signal) {
    const recent = answers.slice(-25);
    const others = answers.slice(0, -25).sort(() => Math.random() - 0.5).slice(0, 15);
    const sample = [...others, ...recent].map((a) => fmtItem(a, 'TA')).join('\n\n').slice(-12000);
    const catCount = {};
    for (const a of answers) catCount[a.cat] = (catCount[a.cat] || 0) + 1;
    const prompt = `我正在做“自我蒸馏”：通过大量问题收集一个人的说话方式、性格、价值观和经历，以后用来生成一个像 TA 的数字分身。下面是 TA 已经回答过的部分内容：

<已有回答>
${sample}
</已有回答>

各类别已回答数量：${JSON.stringify(catCount)}
最近问过的问题（不要重复）：${asked.slice(-80).join(' / ')}

请再出 ${n} 道新题，要求：
1. 优先追问 TA 回答里提到的具体的人、事、经历、观点，挖细节和故事；其次补足回答较少的类别。
2. 题型混合：type="reply"（模拟某人发来一条消息让 TA 回，必须给 from 字段，如 好朋友/妈妈/同事/领导/暧昧对象/陌生人/群聊）约 40%；type="q"（开放问题）约 45%；type="rewrite"（给一句中性书面语让 TA 用自己的话说）约 15%。
3. 口语化、具体、有画面感，每题不超过 60 字，不要说教，不要心理测验腔。
4. cat 只能取：daily, reply, rewrite, opinion, emotion, memory, values, relation, taste, hypo, humor, self, describe。
5. 只输出 JSON 数组，不要任何解释或代码块标记，例如：
[{"type":"q","cat":"memory","text":"……"},{"type":"reply","cat":"reply","from":"妈妈","text":"……"},{"type":"rewrite","cat":"rewrite","text":"……"}]`;
    const raw = await LLM.chat(settings, {
      messages: [{ role: 'user', content: prompt }], size: 'short', temperature: 0.9, effort: 'low', signal,
    });
    const m = raw.match(/\[[\s\S]*\]/);
    if (!m) throw new Error('模型没有按格式返回题目，再试一次就好');
    let arr;
    try { arr = JSON.parse(m[0]); } catch { throw new Error('题目 JSON 解析失败，再试一次就好'); }
    const ok = new Set(['q', 'reply', 'rewrite']);
    const stamp = Date.now().toString(36);
    return arr
      .filter((q) => q && ok.has(q.type) && typeof q.text === 'string' && q.text.trim())
      .map((q, i) => ({
        id: `g-${stamp}-${i}`,
        type: q.type,
        cat: QBANK.CATS[q.cat] && !['free', 'import', 'intro'].includes(q.cat) ? q.cat : (q.type === 'reply' ? 'reply' : q.type === 'rewrite' ? 'rewrite' : 'self'),
        from: q.type === 'reply' ? String(q.from || '好朋友').slice(0, 12) : undefined,
        text: q.text.trim().slice(0, 200),
        gen: true,
      }));
  }

  /* ---------- 聊天记录解析 ----------
   * 支持：
   *   1) 每行 “名字: 内容” / “名字：内容”
   *   2) 微信/QQ 导出常见格式：“名字 2024-01-01 12:00:00” 或 “2024-01-01 12:00 名字” 独占一行，下面几行是内容
   */
  const TIME_RE = /(\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?|\d{1,2}:\d{2}(:\d{2})?)/;
  function parseChat(raw, myName) {
    const lines = String(raw).split(/\r?\n/);
    const msgs = [];
    let cur = null;
    const push = () => { if (cur && cur.text.trim()) msgs.push({ speaker: cur.speaker, text: cur.text.trim() }); cur = null; };
    for (const line of lines) {
      const t = line.trim();
      if (!t) continue;
      let m;
      const isHeader = TIME_RE.test(t) && t.length <= 60;
      // “2024-05-01 20:16:00 小明”：时间在前
      if (isHeader && (m = /^(?:\d{4}[-/.年]\S*\s+)?\d{1,2}:\d{2}(?::\d{2})?\s+(.{1,30})$/.exec(t))) {
        push(); cur = { speaker: m[1].trim(), text: '' }; continue;
      }
      // “小明 2024-05-01 20:13:22”：名字在前
      if (isHeader && (m = /^(.{1,30}?)\s+(\d{4}[-/.年].*|\d{1,2}:\d{2}.*)$/.exec(t)) && !/^\d{4}[-/.年]/.test(m[1])
        && !/[:：]\s*\S/.test(t.replace(/\d{1,2}:\d{2}(:\d{2})?/g, ''))) {
        push(); cur = { speaker: m[1].trim(), text: '' }; continue;
      }
      if ((m = /^([^:：\s][^:：]{0,29})[:：]\s*(.+)$/.exec(t)) && !/^https?$/i.test(m[1])) {
        push(); msgs.push({ speaker: m[1].trim().replace(/^\[.*?\]\s*/, ''), text: m[2].trim() }); continue;
      }
      if (cur) cur.text += (cur.text ? '\n' : '') + t;
      else if (msgs.length) msgs[msgs.length - 1].text += '\n' + t;
    }
    push();
    // 合并相邻同一人的消息
    const merged = [];
    for (const m of msgs) {
      const last = merged[merged.length - 1];
      if (last && last.speaker === m.speaker) last.text += '\n' + m.text;
      else merged.push({ ...m });
    }
    const me = (myName || '').trim();
    const speakers = [...new Set(merged.map((m) => m.speaker))];
    const pairs = [];
    const solo = [];
    if (me) {
      merged.forEach((m, i) => {
        if (m.speaker !== me) return;
        const prev = merged[i - 1];
        if (prev && prev.speaker !== me) pairs.push({ from: prev.speaker, text: prev.text.slice(-300), answer: m.text });
        else solo.push(m.text);
      });
    }
    return { messages: merged.length, speakers, pairs, solo };
  }

  /* ---------- 导出 ---------- */
  function exportPrompt(name, persona, answers) {
    const ex = pickExamples(answers, { k: 80, maxChars: 16000 });
    return twinSystem({ name, persona, examples: ex, relation: '朋友' });
  }

  function exportJSONL(name, answers) {
    const sys = `你是${name}，用${name}平时的说话方式回复。`;
    const rows = [];
    const scenes = new Map();
    for (const a of answers) {
      if (!a.answer) continue;
      if (a.type === 'talk' && a.scene) {
        if (!scenes.has(a.scene)) { scenes.set(a.scene, []); rows.push({ scene: scenes.get(a.scene) }); }
        scenes.get(a.scene).push(a);
        continue;
      }
      const { msg } = asPrompt(a);
      const user = a.type === 'reply' ? `（${a.from}发来）${msg}` : a.type === 'free' ? `写一段：${a.text}` : msg;
      rows.push({ messages: [{ role: 'system', content: sys }, { role: 'user', content: user }, { role: 'assistant', content: a.answer }] });
    }
    // 一段聊天导出成一条多轮对话样本
    return rows.map((r) => {
      if (r.messages) return JSON.stringify(r);
      const msgs = [{ role: 'system', content: sys }];
      r.scene.sort((x, y) => (x.k || 0) - (y.k || 0)).forEach((a, i) => {
        const { msg } = asPrompt(a);
        const user = i === 0 && a.kind === 'dm' ? `（${a.from}发来）${msg}` : msg;
        msgs.push({ role: 'user', content: user || '……' }, { role: 'assistant', content: a.answer });
      });
      return JSON.stringify({ messages: msgs });
    }).join('\n');
  }

  return { stats, statsText, corpusText, fmtItem, buildPersona, pickExamples, twinSystem, stripThink, isChatty, asPrompt, talkHistory, relationOf, generateQuestions, parseChat, exportPrompt, exportJSONL };
})();
