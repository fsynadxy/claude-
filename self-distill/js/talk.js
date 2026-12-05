/* 聊天采集：模型扮演你生活里的各种人（朋友、家人、同事、暧昧对象、陌生人），
 * 主动给你发消息、发朋友圈、在网上发帖子，你像平时一样回复。
 * 你的每一轮回复都会存成一条语料（type: 'talk'），同一段聊天用 scene 串起来。
 */
const Talk = (() => {
  const WHO = ['随机', '好朋友', '家人', '同事/领导', '暧昧对象/恋人', '陌生人', '朋友圈', '网上帖子'];
  const KIND_NAME = { dm: '私聊', moment: '朋友圈', post: '网上的帖子' };

  const REL_WEIGHT = [['好朋友', 34], ['家人', 18], ['同事/领导', 16], ['暧昧对象/恋人', 10], ['陌生人', 10]];
  const MOMENT_REL = ['好朋友', '好朋友', '好朋友', '同事/领导', '家人', '暧昧对象/恋人'];
  const SENDER_HINT = {
    '好朋友': '老同学、发小、室友、闺蜜或兄弟、游戏搭子',
    '家人': '妈、爸、奶奶、表姐、小舅、亲戚群里的长辈',
    '同事/领导': '直属领导、隔壁工位的同事、HR、客户、导师',
    '暧昧对象/恋人': '最近在聊的人、对象',
    '陌生人': '二手买家、房东、快递员、新加的网友、相亲对象、外卖骑手',
  };
  const DEFAULT_NAME = { '好朋友': '老友', '家人': '妈', '同事/领导': '同事', '暧昧对象/恋人': 'TA', '陌生人': '陌生人' };

  const SEEDS = [
    '吃饭', '夜宵', '外卖踩雷', '奶茶', '做饭翻车', '加班', '老板画饼', '同事甩锅', '摸鱼', '发工资',
    '跳槽', '实习', '考试', '论文', '早起', '熬夜', '失眠', '减肥', '健身', '体检',
    '追剧', '综艺', '电影', '演唱会', '抢票', '游戏', '小说', '刷到的视频', '热搜', '八卦',
    '租房', '搬家', '室友', '邻居太吵', '快递丢了', '网购', '买手机', '剪头发失败', '穿搭', '拍照',
    '周末去哪', '旅行计划', '回老家', '过节', '生日', '礼物', '同学聚会', '婚礼份子钱', '催婚', '相亲',
    '宠物', '想养猫', '天气', '堵车', '迟到', '学车', '借东西', '借钱', '求推荐', '帮个忙',
    '吵架了', '道歉', '吐槽', '怀旧', '做了个怪梦', '理财亏钱', '社恐', '好消息', '坏消息', '突然想到你',
  ];

  const pick = (a) => a[Math.floor(Math.random() * a.length)];
  function weighted(list) {
    let r = Math.random() * list.reduce((s, [, w]) => s + w, 0);
    for (const [v, w] of list) if ((r -= w) < 0) return v;
    return list[0][0];
  }

  /* 决定这一场是什么：私聊 / 朋友圈 / 网上的帖子，以及对方和你的关系 */
  function plan(who) {
    if (who === '朋友圈') return { kind: 'moment', rel: pick(MOMENT_REL) };
    if (who === '网上帖子') return { kind: 'post', rel: '陌生人' };
    if (who && who !== '随机' && SENDER_HINT[who]) return { kind: 'dm', rel: who };
    const r = Math.random();
    if (r < 0.12) return { kind: 'moment', rel: pick(MOMENT_REL) };
    if (r < 0.22) return { kind: 'post', rel: '陌生人' };
    return { kind: 'dm', rel: weighted(REL_WEIGHT) };
  }

  function nowText() {
    const d = new Date();
    const h = d.getHours();
    const part = h < 5 ? '凌晨' : h < 9 ? '早上' : h < 12 ? '上午' : h < 14 ? '中午' : h < 18 ? '下午' : h < 23 ? '晚上' : '深夜';
    return `星期${'日一二三四五六'[d.getDay()]}${part} ${h}:${String(d.getMinutes()).padStart(2, '0')}`;
  }

  const ROLE = `你在一个叫“自我蒸馏”的小工具里，扮演用户生活中的各种人，用手机和用户聊天。用户知道你是 AI 扮演的；这样做是为了让 TA 像平时一样自然地回消息，好收集 TA 真实的说话方式。所以你只需要做一个真实、好聊、有血有肉的聊天对象。`;

  const RULES = `怎么聊：
- 像真人用手机打字：口语、短句、有情绪、有具体细节（具体的菜、店、剧、事情经过）。不用书面语，不打官腔，不总结，不说教，不当客服。
- 每次发 1~3 条消息，多数时候 1~2 条，每条单独一行；一条一般不超过 25 个字，偶尔可以长一点。
- 别像采访或心理测验那样连环提问，也别问“你怎么看待……”这种题目式的问题。多分享、吐槽、八卦、求助、约人、抬杠、开玩笑，自然地把话头抛回去。一次最多问一个问题，有时一个都不问。
- 接住用户说的内容：追问细节、说说你自己的看法和经历、反驳、调侃都行。你有自己的性格和立场，不要一味附和。
- 你自己的事可以随便编；但不要替用户编具体经历（比如 TA 的工作、学校、前任）。关于用户的事，不知道就问，或者说得笼统一点。用户说过的事要记住并沿用。
- 可以用 [图片：……] [语音：……] [表情包：……] 表示发了图片、语音或表情包。
- 只输出消息本身：不加名字、引号、括号旁白或解释。
- 什么时候结束：用户说要去忙、要睡了、下线了，或者你们已经互相道别，就回一句简短的告别，然后在最后单独一行写 [结束]。来回 4~8 轮、事情聊完了，你也可以自己找个理由收尾。用户回得很敷衍或者明显不想聊，就早点结束。
  例：
  好嘞 那你快去吧
  [结束]`;

  function aboutUser({ myName, profile }) {
    const lines = [];
    if (myName && myName !== '我') lines.push(`用户的名字或昵称：${myName}`);
    if (profile && profile.trim()) lines.push(`用户自己写的介绍：${profile.trim().slice(0, 600)}`);
    else lines.push('你还不了解用户的身份（学生还是上班族、在哪个城市都不知道），开场别预设太多。');
    return lines.join('\n');
  }

  const KIND_DESC = {
    dm: '私聊：你主动给用户发消息。分享、吐槽、求助、约人、八卦、关心、通知都行。1~3 条，每条一般不超过 25 个字。',
    moment: '朋友圈：messages 里只放 1 条，就是你刚发的朋友圈正文（可以带 [图片：……]）。要有生活气息、让人想评论。用户会在下面评论，之后你回复 TA。',
    post: '网上的帖子：你是一个和用户素不相识的网友。messages 里只放 1 条，就是帖子正文，第一行可以是标题（直接写标题，不要写“标题：”），60~150 字；话题有点争议或者很好笑，让人忍不住想评论。name 写一个网名。用户会在下面评论，之后你以楼主身份回复 TA。',
  };

  function parseJSON(raw) {
    const m = String(raw).match(/\{[\s\S]*\}/);
    if (!m) return null;
    try { return JSON.parse(m[0]); } catch { return null; }
  }

  const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const END_RE = /[[【]\s*结束\s*[\]】]/;
  const END_ALL = new RegExp(END_RE.source, 'g');

  /* 把模型的回复拆成一条条消息，识别 [结束] */
  function parseLines(raw, name) {
    let ended = false;
    const out = [];
    const nameRe = name ? new RegExp('^' + reEsc(name) + '\\s*[:：]\\s*') : null;
    for (let l of String(raw).replace(/```[a-z]*\n?|```/g, '').split(/\n+/)) {
      l = l.trim();
      if (!l) continue;
      if (END_RE.test(l)) { ended = true; l = l.replace(END_ALL, '').trim(); }
      if (nameRe) l = l.replace(nameRe, '');
      l = l.replace(/^(对方|我)\s*[:：]\s*/, '').replace(/^["“](.+)["”]$/, '$1').trim();
      if (l) out.push(l.slice(0, 500));
    }
    return { lines: out.slice(0, 6), ended };
  }

  /* 开一场新的聊天：返回场景对象 */
  async function open(settings, { who, myName, profile, recent = [], signal } = {}) {
    const p = plan(who);
    const prompt = `开一个新场景，你先发。
场景：${KIND_DESC[p.kind]}
你是用户的：${p.rel}（比如${SENDER_HINT[p.rel]}，自己定一个具体身份）
灵感（不用也行，自然最重要）：${pick(SEEDS)}
现在是${nowText()}，内容要符合这个时间。
${aboutUser({ myName, profile })}
${recent.length ? `最近聊过这些，别重复：${recent.join('、')}` : ''}

只输出一个 JSON 对象，不要代码块，不要解释：
{"name":"你在用户手机里的备注名，2~6 个字，比如 妈、老周、林姐、隔壁小王${p.kind === 'post' ? '；帖子就写网名' : ''}","topic":"10 个字以内，这次聊什么","messages":["第一条消息","第二条消息"]}`;
    const raw = await LLM.chat(settings, {
      system: ROLE + '\n\n' + RULES,
      messages: [{ role: 'user', content: prompt }],
      size: 'short', temperature: 1, effort: 'low', signal,
    });
    const j = parseJSON(raw);
    let msgs;
    if (j && Array.isArray(j.messages)) msgs = j.messages.map((m) => String(m ?? '').trim()).filter(Boolean);
    else msgs = parseLines(raw).lines;
    if (p.kind !== 'dm' && msgs.length > 1) msgs = [msgs.join('\n')];
    msgs = msgs.slice(0, 4).map((m) => m.slice(0, 600));
    if (!msgs.length) throw new Error('对方没开口，换一个试试');
    const name = String(j?.name || '').trim().slice(0, 12) || (p.kind === 'post' ? '路过的网友' : DEFAULT_NAME[p.rel]);
    const ts = Date.now();
    return {
      id: ts.toString(36) + Math.random().toString(36).slice(2, 6),
      kind: p.kind, rel: p.rel, name,
      topic: String(j?.topic || '').trim().slice(0, 20) || '闲聊',
      msgs: msgs.map((text) => ({ me: false, text, ts })),
      cut: 0, turns: 0, ended: false, at: ts,
    };
  }

  function identity(sc) {
    if (sc.kind === 'moment') return `你是「${sc.name}」，是用户的${sc.rel}。你刚发了一条朋友圈（就是对话里你的第一条），用户在下面评论了，你们在评论区接着聊。评论区的回复通常更短。`;
    if (sc.kind === 'post') return `你是网友「${sc.name}」，和用户素不相识。你在网上发了个帖子（就是对话里你的第一条），用户在下面评论，你以楼主身份回复 TA，可以争论，可以玩梗。`;
    return `你是「${sc.name}」，是用户的${sc.rel}。这次是你先私聊用户，起因：${sc.topic}。`;
  }

  // 用户在告别：模型经常不按要求写 [结束]，这里自己判断
  const BYE_RE = /(?:去忙了?|忙去了|我去忙|要睡了|我睡了|去睡了|睡觉去了?|晚安|拜拜|再见|我下了|先下了|下线了|先撤了?|先走了|溜了|明天说|明天聊|回头聊|改天聊|回聊|有空再聊|去上课了?|要上课了|上课去了|先这样吧?|(?:^|\s)8{2,}6?)[\s啦了哈啊呀嗷哦噢~～!！。.…]*(?:\p{Extended_Pictographic}|\[[^\]]{1,6}\])*\s*$/u;
  function lastMine(sc) {
    const m = sc.msgs[sc.msgs.length - 1];
    return m && m.me ? m.text.trim().split('\n').pop() : '';
  }
  /* 这次发几条：大多 1~2 条，偶尔 3 条，免得每次都一样多 */
  const howMany = () => { const r = Math.random(); return r < 0.4 ? 1 : r < 0.82 ? 2 : 3; };

  /* 让对方接着说：返回 { lines, ended } */
  async function reply(settings, sc, { myName, profile, signal } = {}) {
    const hist = [{ role: 'user', content: '（场景开始，你先发。）' }];
    for (const m of sc.msgs) {
      const role = m.me ? 'user' : 'assistant';
      const last = hist[hist.length - 1];
      if (last.role === role) last.content += '\n' + m.text;
      else hist.push({ role, content: m.text });
    }
    const bye = BYE_RE.test(lastMine(sc));
    const wrap = bye ? '\n\n用户在告别。回一条简短自然的告别就好，不要再挑起新话题。'
      : sc.turns >= 7 ? `\n\n已经来回聊了 ${sc.turns} 轮，找个自然的理由收尾，最后单独一行写 [结束]。`
      : `\n\n这次发 ${howMany()} 条消息。`;
    const raw = await LLM.chat(settings, {
      system: `${ROLE}\n\n${identity(sc)}\n\n${aboutUser({ myName, profile })}\n\n${RULES}${wrap}`,
      messages: hist,
      size: 'short', temperature: 1, effort: 'low', signal,
    });
    const r = parseLines(raw, sc.name);
    if (!r.lines.length && !r.ended) throw new Error('对方没有回复，再试一次');
    if (bye) { r.ended = true; r.lines = r.lines.slice(0, 2); }
    return r;
  }

  return { WHO, KIND_NAME, open, reply, parseLines, BYE_RE };
})();
