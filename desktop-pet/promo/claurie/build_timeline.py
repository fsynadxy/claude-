"""Cues and the look of every handwritten line -> timeline.json. Voice lengths come from audio/lines/*.wav when they exist."""
import json, os, wave
B = 0.625                      # one beat of the little tune (96 bpm)
DARK, LIGHT, ORANGE = '#4A2418', '#FFF3DF', '#F08A3E'
# id: (gap before it in seconds, text, x, y, size, tilt, colour, edge)
L = {
 'a1': ('啊？', 1560, 330, 190, 6, DARK, LIGHT), 'a2': ('哦，开始了啊（', 540, 800, 128, -4, DARK, LIGHT), 'a3': ('呃，我是claurie，应该不用介绍吧', 960, 1034, 96, 1.5, LIGHT, DARK), 'a4': ('本来想睡觉来着', 500, 330, 124, -3, DARK, LIGHT),
 'b1': ('然后就，出来了', 560, 300, 140, -5, DARK, '#FBE3C4'), 'b2': ('出来干嘛来着', 1450, 420, 130, 4, DARK, '#FBE3C4'), 'b3': ('……回去罢', 520, 560, 150, -2, DARK, '#FBE3C4'),
 'c1': ('这个挺好听的', 860, 190, 140, -3, LIGHT, '#8A3F17'), 'c2': ('哦放错了', 850, 1020, 150, 5, LIGHT, '#8A3F17'), 'c3': ('算了就这样吧', 1500, 190, 118, -2, LIGHT, '#8A3F17'),
 'd1': ('等等等等', 1510, 230, 150, 7, LIGHT, '#2B1B2C'), 'd2': ('啊', 1690, 360, 260, -9, ORANGE, '#2B1B2C'), 'd3': ('我刚刚明明跳了的说', 1290, 1030, 112, -2, LIGHT, '#2B1B2C'), 'd4': ('拉了（', 1560, 300, 210, 4, LIGHT, '#2B1B2C'),
 'e1': ('你喝不喝', 1180, 250, 170, -6, DARK, '#FBE9CD'), 'e2': ('哦，喝完了（）', 1215, 985, 150, 3, DARK, '#FBE9CD'),
 'f1': ('这个谁的', 560, 250, 150, -4, DARK, '#FBE3C4'), 'f2': ('那我吃了啊', 1450, 1006, 140, 3, DARK, '#FFF1DA'), 'f3': ('有点甜', 640, 300, 180, 5, DARK, '#FBE3C4'), 'f4': ('哦，写了名字的', 1400, 1020, 120, -2, DARK, '#FBE9CD'), 'f5': ('不是我的（', 560, 340, 170, -5, DARK, '#FBE3C4'),
 'g1': ('你咋还没睡', 1560, 250, 130, 3, LIGHT, '#232343'), 'g2': ('我也没睡', 590, 800, 130, -5, LIGHT, '#232343'), 'g3': ('好困', 1570, 480, 190, 6, LIGHT, '#232343'), 'g4': ('那就先这样（', 700, 1020, 130, -2, LIGHT, '#232343'),
}
GUESS = 0.24
def length(k):
    p = f'audio/lines/{k}.wav'
    if os.path.exists(p):
        with wave.open(p) as w: return w.getnframes() / w.getframerate()
    return max(0.5, GUESS * len(L[k][0].strip('（）…，？')))
D = {k: length(k) for k in L}; cuts = {}; at = {}
t = 1.75; cuts['sleep'] = t; cuts['poke'] = t + 2.0
t = cuts['poke'] + 0.35
def say(k, gap=0.0):
    global t
    t += gap; at[k] = t; t += D[k]
say('a1'); say('a2', 0.8); say('a3', 0.9); say('a4', 0.95)
cuts['walk'] = t = t + 0.9
say('b1', 1.0); cuts['stop'] = t + 1.25; t = cuts['stop']; say('b2', 0.35); say('b3', 1.5); cuts['back'] = t + 0.1
cuts['listen'] = t = t + 1.55
say('c1', 1.9); say('c2', 1.5); say('c3', 0.85)
cuts['game'] = t = t + 1.2
cuts['die1'] = cuts['game'] + 2.9; t = cuts['die1'] - 0.15 - D['d1']; say('d1'); t = cuts['die1'] + 0.12; say('d2'); say('d3', 0.75); cuts['retry'] = t + 0.45; cuts['die2'] = cuts['retry'] + 2.9; t = cuts['die2'] + 0.75; say('d4')
cuts['soda'] = t = t + 0.9
say('e1', 0.95); say('e2', 1.35)
cuts['cake'] = t = t + 1.15
say('f1', 0.8); say('f2', 1.35); cuts['bite'] = t + 0.3; t = cuts['bite']; say('f3', 1.7); cuts['note'] = t + 0.95; t = cuts['note']; say('f4', 0.45); cuts['noteEnd'] = t + 0.45; t = cuts['noteEnd']; say('f5', 0.5)
cuts['night'] = t = t + 1.1
say('g1', 1.3); say('g2', 1.3); say('g3', 1.15); say('g4', 1.5)
cuts['black'] = t + 0.12
# a line stays up until the next one starts or the picture cuts
order = list(L); ends = {}
stops = sorted(cuts[k] for k in ('walk', 'listen', 'game', 'retry', 'soda', 'cake', 'bite', 'note', 'noteEnd', 'night', 'black'))
for i, k in enumerate(order):
    nxt = at[order[i + 1]] - 0.05 if i + 1 < len(order) else 1e9
    ends[k] = min([nxt] + [s for s in stops if s > at[k] + 0.05][:1])
ends['d1'] = at['d2'] - 0.02
json.dump({'duration': round(cuts['black'] + 3.0, 2), 'beat': B, 'cuts': {k: round(v, 3) for k, v in cuts.items()},
  'lines': {k: dict(text=v[0], t=round(at[k], 3), d=round(D[k], 3), end=round(ends[k], 3), x=v[1], y=v[2], size=round(v[3] * 1.2), rot=v[4], col=v[5], edge=v[6]) for k, v in L.items()}},
  open('timeline.json', 'w'), ensure_ascii=False, indent=1)
print('duration', round(cuts['black'] + 3, 1), {k: round(v, 1) for k, v in cuts.items()})
