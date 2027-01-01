"""Cues and the place of every subtitle -> timeline.json. Voice lengths come from audio/lines/*.wav."""
import json, os, wave
B = 0.6                        # one beat (100 bpm)
# what each of them writes looks a little different
LOOK = {'c': ('#FFF1DA', '#5A2C14'), 'd': ('#FFE3DD', '#8A2B22'), 'r': ('#FFFFFF', '#2F2A33')}
STAGE = {'c': (800, 1036), 'd': (1120, 1036), 'r': (960, 1036)}      # on stage they are ordinary subtitles
CELL = {'c': (440, 262), 'd': (1478, 262), 'r': (960, 340)}          # in the little room they float over each head
LOW = (960, 1000)
# id: (who, text, (x, y) or None for the scene's place, size, tilt)
L = {
 'a1': ('c', '大家好，这次要讲的有点多', None, 100, 0), 'a2': ('d', '那从哪讲起', None, 100, 1), 'a3': ('c', '1.5.1', None, 120, -1),
 'b1': ('c', '这版开始能看立绘了', None, 100, 0), 'b1a': ('d', '两根手指能放大，想看哪看哪', None, 98, 0),
 'b2': ('d', '1.5.2，换人的时候，声音跟着换', None, 96, 0), 'b2a': ('c', '角色卡也一起换，改过的会记住', None, 96, 0), 'b3': ('c', '还能发图片给我们看', None, 100, 0), 'b3a': ('d', '看不到的话，我会直说', None, 100, 0), 'b3b': ('c', '自己填的接口连不上，会告诉你哪里不对', None, 88, 0),
 'b4': ('d', '1.5.3，能自己塞声音进来', None, 100, 0), 'b4a': ('c', '压缩包、文件夹都行，会自己认', None, 96, 0), 'b4b': ('d', '要是念不出来，就换回原来的', None, 98, 0),
 'b5': ('c', '1.6，会记事情，也会提醒你', None, 100, 0), 'b6': ('d', '说过的我都记着呢', (1330, 1000), 112, -2), 'b6a': ('c', '跟我说明早八点叫你，到点我就来', (960, 1020), 100, 0), 'b6b': ('d', '现在几点我也知道，太晚了会催你睡', (960, 1020), 98, 0), 'b6c': ('c', '换手机的话，能备份带走', (960, 1020), 106, 0), 'b6d': ('d', '不满意的话，可以让我重说一遍', (960, 1020), 106, 0),
 'b7a': ('d', '1.6.1，旁边空的地方，不挡你点了', (960, 1020), 98, 0), 'b7b': ('c', '还有个穿透模式', (960, 1020), 108, 0), 'b7': ('d', '戳不到我了', (960, 1020), 112, 1), 'b8': ('c', '是能戳到后面了', (960, 1020), 108, -1), 'b8a': ('c', '打游戏看视频的时候，开着就行', (960, 1020), 100, 0), 'b9': ('c', '然后是1.7——', None, 110, 0),
 'b10': ('r', '我靠（', (1330, 300), 190, -7), 'b11': ('r', '这哪（', (960, 1036), 130, 2), 'b12': ('c', '稿子上没有这个', None, 104, 0), 'b13': ('d', '先绑了再说', None, 116, 2),
 'c1': ('c', '名字', None, 128, -3), 'c2': ('r', 'claurie（', None, 120, 2), 'c3': ('c', '从哪来的', (440, 980), 130, -3), 'c4': ('r', '上面（', (1440, 900), 150, 3), 'c5': ('d', '你来干嘛', None, 124, 3), 'c6': ('r', '不知道，走着走着就掉下来了（', (960, 340), 92, -1),
 'c7': ('d', '我蛋糕是不是你吃的', (960, 1010), 138, 1), 'c8': ('r', '哪个蛋糕', (1430, 900), 130, 3), 'c9': ('d', '写了名字的那个', (960, 190), 130, -2), 'c10': ('r', '哦，那个挺好吃的（', (960, 1000), 126, 2), 'c11': ('c', '承认了', (1400, 900), 150, -3),
 'c12': ('d', '那你赔我', None, 130, 4), 'c13': ('r', '没钱的说（', None, 116, -2),
 'c13a': ('d', '你说话怎么怪怪的', (1290, 1010), 118, 2), 'c13b': ('r', '哪里怪了的说', (560, 1010), 118, -2), 'c13c': ('d', '就这里', (1330, 1010), 130, 2), 'c13d': ('r', '哦，习惯了来着（', (610, 1010), 118, -2),
 'c13e': ('d', '还有那半个括号，另一半呢', (960, 640), 116, 1), 'c13f': ('r', '忘了（', (960, 660), 150, -2),
 'c14': ('c', '那留下来干活', (1380, 940), 124, -2), 'c15': ('r', '包吃吗（', (1430, 900), 140, 3), 'c16': ('d', '饭可以，蛋糕不行', None, 112, 2), 'c17': ('r', '能先解开不（', None, 116, -1),
 'c18': ('c', '先干活', None, 128, -3),
 'w1': ('r', '你俩边上毛毛的（', None, 108, 0), 'w2': ('d', '哪里毛了', None, 112, 1), 'w3': ('r', '进去（', None, 130, -2), 'w4': ('c', '哎，那是我的书', (620, 1036), 108, -3), 'w5': ('r', '别动别动（', (1330, 1036), 116, 3),
 'x1': ('c', '诶，这是我？', None, 116, -1), 'x2': ('d', '这谁啊', None, 120, 2), 'x3': ('d', '那原来的我呢', None, 112, 0), 'x4': ('r', '再进去一趟就——', None, 112, 0), 'x5': ('d', '真的变回来了', None, 112, 0), 'x6': ('c', '……你倒是听她说完', None, 104, 0), 'w8': ('r', '累了，下班（', None, 112, 0),
 'd1': ('c', '好，继续。1.7，我们都重新画了', None, 96, 0), 'd2': ('d', '这个是以前的我', (960, 1020), 112, 0), 'd3': ('d', '线条有点碎', (400, 960), 118, 0), 'd4': ('c', '现在顺多了', (400, 960), 118, 0),
 'd5': ('d', '想看旧的，就按这个', (960, 1030), 108, 0), 'd6': ('c', '哎，别按我的', (960, 1030), 116, -2),
 'd7': ('r', '我没有旧的（', (960, 1030), 112, 0), 'd8': ('r', '我有立绘，自己去看（', (960, 1030), 108, 0), 'd9': ('r', '声音要下一下，一百多兆（', (960, 1030), 104, 0),
 'e0': ('c', '还有三个下载不动的声音，也修好了', (960, 1036), 96, 0), 'e0a': ('d', '话太长会分开念，不用干等', (960, 1036), 100, 0),
 'e1': ('c', '就这些，去更新吧', None, 108, 0), 'e2': ('d', '她还绑着呢', None, 108, 0), 'e3': ('c', '忘了', None, 116, 0), 'e4': ('r', '没事，我先睡了（', None, 112, 0),
}
def length(k):
    p = f'audio/lines/{k}.wav'
    if os.path.exists(p):
        with wave.open(p) as w: return w.getnframes() / w.getframerate()
    return 0.24 * len(L[k][1])
D = {k: length(k) for k in L}; cuts = {}; at = {}; t = 0.0
def cut(k, gap=0.0):
    global t
    t += gap; cuts[k] = t
def say(k, gap=0.25):
    global t
    t += gap; at[k] = t; t += D[k]
cut('curtain', 1.7); say('a1', 1.15); say('a2', 0.3)
cut('p151', 0.35); say('a3', 0.05); say('b1', 0.35); cut('p151b', 0.3); say('b1a', 0.15)
cut('p152', 0.6); say('b2', 0.1); cut('p152b', 0.3); say('b2a', 0.15)
cut('photo', 0.45); say('b3', 0.1); cut('photo2', 0.25); say('b3a', 0.2); cut('api', 0.4); say('b3b', 0.1)
cut('p153', 0.6); say('b4', 0.1); cut('p153b', 0.25); say('b4a', 0.1); cut('p153c', 0.3); say('b4b', 0.1)
cut('p160', 0.6); say('b5', 0.1)
cut('memo', 0.45); say('b6', 0.25)
cut('remind', 0.9); say('b6a', 0.3); cut('late', 0.75); say('b6b', 0.35); cut('backup', 0.7); say('b6c', 0.35); cut('redo', 0.65); say('b6d', 0.3)
cut('gap', 0.9); say('b7a', 0.35); cut('mode', 0.65); say('b7b', 0.25); cut('through', 0.2); say('b7', 0.9); cut('press', 0.3); say('b8', 0.45); cut('play', 0.6); say('b8a', 0.3)
cut('p170', 0.75); say('b9', 0.35)
cut('fall', 0.12); say('b10', 0.08); cut('crash', 0.02)
say('b11', 1.35); say('b12', 0.75); say('b13', 0.45)
cut('fight', 0.2); cut('card', 1.45)
cut('cell', 1.9); say('c1', 1.15); say('c2', 0.4)
cut('up', 0.4); say('c3', 0.2); say('c4', 0.4)
cut('cell2', 0.75); say('c5', 0.15); say('c6', 0.35)
cut('lean', 0.55); say('c7', 0.45)
cut('which', 0.3); say('c8', 0.35)
cut('plate', 0.3); say('c9', 0.3)
cut('tasty', 0.45); say('c10', 0.5)
cut('noted', 0.45); say('c11', 0.45)
cut('pay', 0.5); say('c12', 0.15); say('c13', 0.4)
cut('odd', 0.45); say('c13a', 0.45); say('c13b', 0.35); say('c13c', 0.3); say('c13d', 0.5)
cut('pile', 0.5); say('c13e', 0.45); say('c13f', 0.55)
cut('hire', 1.15); say('c14', 0.35)
cut('food', 0.35); say('c15', 0.3)
cut('cell3', 0.3); say('c16', 0.15); say('c17', 0.6)
say('c18', 0.75)
# the wardrobe: both go in old and come out new; Claudette cannot wait for the explanation and goes in again
cut('closet', 0.65); say('w1', 1.5); say('w2', 0.35); say('w3', 0.5); cut('shove', 0.1); cut('inside', 1.25); say('w4', 0.75); say('w5', 0.35); cut('reveal', 1.0)
say('x1', 1.45); say('x2', 0.4); say('x3', 0.45); say('x4', 0.35); cut('again'); cut('inside2', 0.45); cut('reveal2', 1.15); say('x5', 0.95); say('x6', 0.55); say('w8', 0.55)
cut('stage2', 0.8); say('d1', 0.85)
cut('old', 0.4); say('d2', 0.45); cut('zoom', 0.3); say('d3', 0.45); cut('new', 0.35); say('d4', 0.35)
cut('moves', 0.9); cut('switch', B * 10)
say('d5', 0.5); cut('flip', 0.1); cut('hers', 2.35); cut('mash', 0.4); say('d6', 0.75)
cut('hop', 0.9); say('d7', 1.35); cut('art', 0.5); say('d8', 0.3); cut('load', 0.5); say('d9', 0.25)
cut('fixed', 0.75); say('e0', 0.35); cut('long', 0.55); say('e0a', 0.3)
cut('end', 0.7); say('e1', 0.5); say('e2', 0.55); say('e3', 0.45); say('e4', 0.6)
cut('black', 1.3); cut('close', 1.9)
# after the end: what the two small versions brought, and the three of them as line drawings
cut('v1701', 3.0); cut('v1702', 5.6); cut('lines', 6.0); dur = t + 7.4
order = list(L); stops = sorted(cuts.values()); ends = {}
for i, k in enumerate(order):
    stay = at[k] + D[k] + 0.9
    if i + 1 < len(order): stay = min(stay, at[order[i + 1]] - 0.05)
    ends[k] = min([stay] + [s for s in stops if s > at[k] + 0.1 and k != 'b10'][:1])
ends['b10'] = cuts['crash']; ends['b9'] = cuts['fall']
cell = [k for k in order if k.startswith('c')]; out = {}
for k, (w, text, pos, size, rot) in L.items():
    x, y = pos or (CELL if k in cell else STAGE)[w]; col, edge = LOOK[w]
    out[k] = dict(who=w, text=text, t=round(at[k], 3), d=round(D[k], 3), end=round(ends[k], 3), x=x, y=y, size=size, rot=rot, col=col, edge=edge)
json.dump({'duration': round(dur, 2), 'beat': B, 'cuts': {k: round(v, 3) for k, v in cuts.items()}, 'lines': out}, open('timeline.json', 'w'), ensure_ascii=False, indent=1)
print('duration', round(dur, 1), {k: round(v, 1) for k, v in cuts.items()})
