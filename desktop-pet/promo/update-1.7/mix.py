"""Everything you hear: the three voices (audio/lines), the music and the noises of each scene -> audio/mix.wav"""
import json, numpy as np, wave, os
from scipy.signal import lfilter, butter, sosfilt
SR = 44100; T = json.load(open('timeline.json')); C, V, B = T['cuts'], T['lines'], T['beat']
n = int(T['duration'] * SR); rng = np.random.default_rng(4)
music, sfx, voice = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros(n)
def put(buf, x, t, g=1.0, pan=0.0, end=None):
    i = int(t * SR); x = np.asarray(x, float)
    if end is not None:                                       # whoever is playing simply stops
        m = int((end - t) * SR)
        if m <= 0: return
        if m < len(x): x = x[:m].copy(); k = min(400, m); x[-k:] *= np.linspace(1, 0, k)
    j = min(n, i + len(x))
    if j > i >= 0: buf[i:j] += x[:j - i, None] * g * np.array([1 - max(0, pan), 1 + min(0, pan)])
def bp(x, lo, hi, order=2): return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, f, order=2): return sosfilt(butter(order, f, 'low', fs=SR, output='sos'), x)
noise = lambda d: rng.standard_normal(int(d * SR))
tt = lambda d: np.arange(int(d * SR)) / SR
midi = lambda m: 440 * 2 ** ((m - 69) / 12)
def pluck(m, d=1.5, bright=0.5, damp=0.994):
    f = midi(m + rng.normal(0, 0.05)); N = int(SR / f - 0.5); c = SR / f - 0.5 - N; x = np.zeros(int(d * SR)); b = lp(noise(N / SR + 0.001), 1500 + 5000 * bright)[:N]; x[:N] = b / (abs(b).max() + 1e-9)
    a = np.zeros(N + 3); a[0] = 1; a[N:] = -damp * np.array([0.5 * (1 - c), 0.5, 0.5 * c])      # a soft string, tuned between samples
    y = lfilter([1], a, x); return bp(y, 120, 7000, 1) * np.minimum(1, (len(y) - np.arange(len(y))) / 800)
CH = {'C': [67, 60, 64, 72], 'Am': [69, 60, 64, 69], 'F': [69, 60, 65, 69], 'G7': [67, 62, 65, 71], 'Em': [67, 64, 67, 71]}
def strum(name, t, g=0.3, up=False, end=None, d=1.4, mute=False):
    for k, m in enumerate(CH[name][::-1] if up else CH[name]): put(music, pluck(m, 0.14 if mute else d, 0.6 if not up else 0.35), t + k * (0.011 + rng.random() * 0.009), g * (0.8 + rng.random() * 0.35), (k - 1.5) * 0.12, end)
def tune(t0, t1, beat=B, chords=('C', 'Am', 'F', 'G7'), g=0.26, mel=True):
    M = [[76, None, 79, 76], [74, 72, None, 74], [69, 72, 77, None], [76, 74, 71, None]]
    i = 0
    while t0 + i * beat < t1:
        t = t0 + i * beat + rng.normal(0, 0.014); bar, q = i // 4, i % 4; c = chords[bar % 4]
        if q != 2: strum(c, t, g, False, t1)
        else: strum(c, t, g * 0.7, False, t1, mute=rng.random() < 0.6)
        if q in (1, 3): strum(c, t + beat * 0.56, g * 0.55, True, t1, 0.7)
        if mel and bar % 4 < 4 and M[bar % 4][q]: put(music, pluck(M[bar % 4][q], 1.2, 0.9), t + 0.02, g * 1.5, 0.15, t1)
        i += 1
def toy(m, d): x = tt(d); f = midi(m) * (1 + 0.006 * np.sin(2 * np.pi * 5.2 * x)); ph = np.cumsum(f * np.ones_like(x)) / SR * 2 * np.pi; return lp(np.sin(ph) + 0.35 * np.sign(np.sin(ph)) + 0.25 * np.sin(3 * ph), 3200) * np.exp(-x * 1.8) * np.minimum(1, x * 200)
def beat_box(a, b, end):
    M = [69, 72, 76, 74, 72, None, 69, 67, 65, 69, 72, 71, 69, None, 67, None]; ch = ['Am', 'F', 'C', 'G7']; i = 0; h = B / 2
    while a + i * h < b:
        t = a + i * h
        if i % 4 == 0: x = tt(0.2); put(music, np.sin(2 * np.pi * (50 + 110 * np.exp(-x * 30)) * x) * np.exp(-x * 16), t, 0.5, 0, end); put(music, lp(toy(CH[ch[i // 8 % 4]][1] - 24, 0.5), 600), t, 0.5, 0, end)
        if i % 4 == 2: put(music, bp(noise(0.13), 900, 5200) * np.exp(-tt(0.13) * 32), t, 0.32, 0, end)
        put(music, bp(noise(0.04), 6000, 12000) * np.exp(-tt(0.04) * 110), t + (0.03 if i % 2 else 0), 0.16, 0.3, end)
        if M[i % 16]: put(music, toy(M[i % 16], 0.55), t, 0.17, -0.1, end)
        i += 1
def sq(f0, f1, d, duty=0.5): x = tt(d); ph = np.cumsum(np.geomspace(f0, f1, len(x))) / SR; return lp(np.where(ph % 1 < duty, 1.0, -1.0), 5200)
LN = {k: v['t'] for k, v in V.items()}; END = {k: v['t'] + v['d'] for k, v in V.items()}
def sin(f, d, k): x = tt(d); return np.sin(2 * np.pi * f * x) * np.exp(-x * k)
def sweep(f0, f1, d): x = tt(d); return np.sin(2 * np.pi * np.cumsum(np.geomspace(f0, f1, len(x))) / SR)
def swish(t, d=0.35, lo=900, hi=5000, g=0.3): x = bp(noise(d), lo, hi) * np.hanning(int(d * SR)); put(sfx, x, t, g)
def thump(t, g=0.6, f=70, d=0.3): x = tt(d); put(sfx, np.sin(2 * np.pi * (f + 90 * np.exp(-x * 40)) * x) * np.exp(-x * 15) + lp(noise(d), 900) * np.exp(-x * 30) * 0.8, t, g)
def knock(t, f=900, g=0.3, pan=0.0): x = tt(0.09); put(sfx, (np.sin(2 * np.pi * f * x) + 0.6 * np.sin(2 * np.pi * f * 2.7 * x)) * np.exp(-x * 55) + bp(noise(0.09), 800, 5000) * np.exp(-x * 90) * 0.6, t, g, pan)
def click(t, up=True, g=0.4): knock(t, 1900 if up else 1400, g); knock(t + 0.035, 2600 if up else 1800, g * 0.6)
def boing(t, g=0.16): d = 0.24; x = tt(d); put(sfx, np.sin(2 * np.pi * (190 + 260 * x / d) * x + 2.2 * np.sin(2 * np.pi * 17 * x)) * np.exp(-x * 9), t, g); put(sfx, lp(noise(0.12), 700) * np.exp(-tt(0.12) * 32), t + 0.19, g * 2)
def ding(t, m=88, g=0.14): put(sfx, sin(midi(m), 0.9, 6), t, g); put(sfx, sin(midi(m) * 2.76, 0.5, 12), t, g * 0.4)
def tink(t, g=0.11, m=96): put(sfx, sin(midi(m), 0.35, 16), t, g); put(sfx, sin(midi(m) * 1.51, 0.3, 22), t, g * 0.6); put(sfx, sin(midi(m) * 1.02, 0.2, 24), t + 0.11, g * 0.45)
def tone(a, b, f, g): x = lp(noise(b - a), f); x = x / (abs(x).max() + 1e-9); k = int(0.05 * SR); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k); put(sfx, x, a, g)
# ---- curtain up, the talk
strum('C', 0.15, 0.3); strum('F', 0.55, 0.26); strum('C', 0.95, 0.34); put(music, pluck(84, 1.2, 0.9), 1.0, 0.3)
swish(C['curtain'] - 0.05, 1.1, 300, 2600, 0.4); tone(C['curtain'], C['fall'], 300, 0.02)
tune(C['curtain'] + 0.4, C['memo'], B, g=0.22); tune(C['memo'] + 0.05, C['gap'], B, ('F', 'G7', 'Em', 'Am'), g=0.17, mel=False); tune(C['gap'] + 0.05, C['play'], B, g=0.22); tune(C['p170'] + 0.05, C['fall'] - 0.1, B, g=0.22)
for k in ('p151', 'p151b', 'p152', 'p152b', 'photo', 'photo2', 'api', 'p153', 'p153b', 'p153c', 'p160', 'p170'):                 # the eraser, twice across
    for q in range(3): swish(C[k] + q * 0.15, 0.17, 1100, 4200, 0.28)
swish(C['memo'], 0.35, 1500, 7000, 0.22)
for k in range(4): swish(C['memo'] + (0.3, 0.55, 0.8, 1.1)[k], 0.22, 2500, 8000, 0.09)
for q in (1.5, 1.66): swish(C['memo'] + q, 0.18, 2000, 7000, 0.2)
put(sfx, sweep(900, 300, 0.25) * np.hanning(int(0.25 * SR)), C['through'] + 0.25, 0.12); swish(C['through'] + 0.45, 0.3, 500, 2500, 0.2)
p = C['press'] + 0.62; click(p, True, 0.5); ding(p + 0.03, 88); ding(p + 0.11, 93)
for i in range(7): ding(p + 0.2 + i * 0.07, 90 + (i * 5) % 12, 0.05)
# ---- the longer look at 1.6: an alarm, a late night, a move to another phone, another try
r = LN['b6a'] + V['b6a']['d'] * 0.55
for k, t in enumerate(np.arange(C['remind'] + 0.1, r, 0.5)): knock(t, 2100 if k % 2 else 1700, 0.1)
for k, t in enumerate(np.arange(r, C['late'] - 0.05, 0.075)): ding(t, 98 if k % 2 else 95, 0.03 if t < END['b6a'] else 0.06)
ding(r + 0.05, 84, 0.1); ding(r + 0.15, 88, 0.1)
x = tt(C['backup'] - C['late']); put(sfx, lp(np.sin(2 * np.pi * 4300 * x) * (np.sin(2 * np.pi * 27 * x) > 0) * (np.sin(2 * np.pi * 0.83 * x) > 0.1), 6000), C['late'], 0.014, 0.4)
ding(LN['b6b'] + V['b6b']['d'] * 0.5, 84, 0.07); d = 0.9; put(sfx, bp(noise(d), 400, 1500) * np.hanning(int(d * SR)) ** 1.4, END['b6b'] - 0.1, 0.12)
swish(LN['b6c'] + 0.15, 1.2, 300, 2200, 0.25); thump(LN['b6c'] + 1.45, 0.6, 110, 0.18); [ding(LN['b6c'] + 1.5 + k * 0.07, m, 0.06) for k, m in enumerate((84, 88, 91))]
P = LN['b6d'] + V['b6d']['d'] * 0.62; click(P, True, 0.4); ding(P + 0.38, 88, 0.09); ding(P + 0.47, 91, 0.09)
# ---- and at 1.6.1: taps that hit nothing, then one that does; a game played right through her
M = LN['b7a'] + V['b7a']['d'] * 0.55; t = C['gap'] + 0.05
for k in range(1, 9):
    if C['gap'] + k * np.pi / 5 < M: put(sfx, lp(sq(170, 120, 0.12), 900) * np.exp(-tt(0.12) * 20), C['gap'] + k * np.pi / 5, 0.16)
swish(M, 0.35, 1500, 7000, 0.25); click(M + 0.75, True, 0.45); [ding(M + 0.8 + k * 0.06, 90 + (k * 5) % 12, 0.05) for k in range(6)]; click(LN['b7b'] + 0.87, True, 0.45)
A = [[69, 72, 76, 72], [65, 69, 72, 69], [67, 71, 74, 71], [64, 68, 71, 76]]; h = B / 4
for i in range(int((C['p170'] - C['play']) / h)): m = A[i // 8 % 4][i % 4]; put(music, sq(midi(m), midi(m), h * 0.8, 0.25) * np.exp(-tt(h * 0.8) * 9), C['play'] + i * h, 0.075, 0.1, C['p170']); i % 2 or put(music, sq(midi(A[i // 8 % 4][0] - 24), midi(A[i // 8 % 4][0] - 24), h * 1.4), C['play'] + i * h, 0.06, 0, C['p170'])
for i in range(4):
    t = C['play'] + (980 + 700 * i) / 620
    if t < C['p170'] - 0.1: put(sfx, sq(300, 760, 0.16), t - 0.42, 0.09); put(sfx, np.r_[sq(988, 988, 0.05), sq(1319, 1319, 0.12) * np.exp(-tt(0.12) * 14)], t, 0.07)
# ---- something falls out of the sky
d = C['crash'] - C['fall']; put(sfx, sweep(2300, 420, d) * np.linspace(0.25, 1, int(d * SR)), C['fall'], 0.13)
c = C['crash']; thump(c, 1.3, 48, 0.6); put(sfx, lp(noise(0.9), 2600) * np.exp(-tt(0.9) * 7), c, 0.75); put(sfx, bp(noise(0.12), 1200, 7000) * np.exp(-tt(0.12) * 40), c, 0.7)
for i in range(13): knock(c + 0.08 + rng.random() * 0.95, rng.uniform(380, 1500), 0.34 * (1 - i / 16), rng.uniform(-0.6, 0.6))
for i in range(6): x = tt(0.1); put(sfx, np.sin(2 * np.pi * (2900 + 700 * np.sin(x * 70 + i)) * x) * np.hanning(len(x)), c + 0.74 + i * 0.11, 0.04, (-1) ** i * 0.4)
swish(LN['b12'] - 0.55, 0.16, 2200, 8000, 0.2); swish(LN['b12'] - 0.35, 0.16, 2200, 8000, 0.2)
f = C['fight']
for i in range(17): thump(f + i * 0.082 + rng.random() * 0.02, 0.22 + 0.25 * rng.random(), rng.uniform(70, 150), 0.14); (knock if i % 3 else lambda t, *a: put(sfx, sweep(300, 900, 0.09) * np.hanning(int(0.09 * SR)), t, 0.14))(f + i * 0.082 + 0.03, rng.uniform(500, 1600), 0.16)
put(sfx, bp(noise(1.2), 400, 1800) * np.hanning(int(1.2 * SR)), f + 0.05, 0.3)
# ---- the little theatre: a slow bass that means business
for k, (m, q) in enumerate(((45, 0), (52, 0.02), (57, 0.04), (60, 0.06), (63, 0.08))): put(music, pluck(m, 2.0, 0.5, 0.997), C['card'] + 0.12 + q, 0.42)
put(music, pluck(44, 1.6, 0.4, 0.997), C['card'] + 1.15, 0.5); tone(C['cell'], C['closet'], 160, 0.05)
for q in (0.12, 0.34, 0.56): put(sfx, bp(noise(0.08), 90, 260) * 3 + bp(noise(0.08), 2500, 6000) * 0.5, C['cell'] + q, 0.18)
hush = END['c17'] - 0.9; i = 0; W = [45, None, 48, 50, 51, None, 52, 48, 45, None, 43, 41, 40, None, 44, 40]; t = C['cell'] + 0.75
while t < hush:
    m = W[i % 16]
    if m: put(music, pluck(m, 0.7, 0.28, 0.995), t + rng.normal(0, 0.006), 0.62, 0, hush)
    if i % 2: put(music, bp(noise(0.06), 3500, 9000) * np.exp(-tt(0.06) * 60), t, 0.07, 0.3, hush)
    if i % 8 == 6: put(music, pluck((63, 64, 60, 57)[i // 8 % 4], 1.0, 0.6), t + B / 2, 0.13, 0.4, hush)
    t += B; i += 1
for t in np.arange(C['cell'] + 1.3, C['up'], 1.65): put(sfx, sweep(1150, 1420, 0.16) * np.hanning(int(0.16 * SR)), t, 0.018)
for i in range(5): knock(LN['c4'] + 0.45 + i * 0.13, 700 + 190 * i, 0.13, 0.4)
def sting(t, notes, g=0.34): [put(music, pluck(m, 1.5, 0.8, 0.997), t + k * 0.012, g) for k, m in enumerate(notes)]
sting(C['lean'] + 0.05, (45, 51, 57, 63)); sting(C['plate'] + 0.05, (44, 50, 56, 62)); swish(LN['c9'] + 0.2, 0.5, 2000, 6000, 0.13)
for k, m in enumerate((72, 76, 79, 84)): put(music, pluck(m, 0.8, 0.9), C['tasty'] + 0.15 + k * 0.08, 0.2)
swish(C['noted'] + 0.05, 0.25, 1500, 7000, 0.2); thump(LN['c11'] + 0.1, 0.9, 90, 0.2); sting(C['odd'] + 0.1, (57, 58), 0.16); swish(LN['c13c'] - 0.05, 0.35, 2000, 6000, 0.15)
for k, q in (('c2', 0), ('c4', .5), ('c6', 0), ('c10', .5), ('c13', 0), ('c13d', .5), ('c13f', 0)): tink(END[k] + 0.64 + q * 0.3, 0.13 if k == 'c13f' else 0.055 if q else 0.08, 94 if k == 'c13f' else 96)
for k, m in enumerate((79, 84, 88)): ding(C['food'] + 0.08 + k * 0.07, m, 0.06)
x = tt(C['closet'] - hush - 0.3); cr = np.sin(2 * np.pi * 4300 * x) * (np.sin(2 * np.pi * 27 * x) > 0) * (np.sin(2 * np.pi * 0.83 * x) > 0.1); put(sfx, lp(cr, 6000) * np.minimum(1, x * 2), hush + 0.3, 0.016, 0.4)
# ---- the wardrobe
def scuffle(a, b, g=1.0):
    t = a
    while t < b: thump(t, (0.2 + 0.25 * rng.random()) * g, rng.uniform(80, 160), 0.14); knock(t + 0.05, rng.uniform(500, 1500), 0.16 * g, rng.uniform(-0.4, 0.4)); t += rng.uniform(0.1, 0.19)
    for t in np.arange(a + 0.1, b - 0.2, 0.55): swish(t, 0.2, 1500, 7000, 0.22 * g); [knock(t + 0.3 + q, 3200, 0.14 * g) for q in (0, 0.07)]
def slam(t): thump(t, 1.2, 75, 0.35); put(sfx, lp(noise(0.25), 2200) * np.exp(-tt(0.25) * 18), t, 0.8)
def creak(t): put(sfx, sweep(420, 760, 0.3) * np.sign(np.sin(2 * np.pi * 46 * tt(0.3))) * np.hanning(int(0.3 * SR)), t, 0.07)
a = C['closet']; P = [(60, 0), (64, 2), (67, 3), (64, 4), (57, 6), (60, 8), (64, 9), (62, 10), (55, 12), (59, 14), (62, 15)]; t = a + 0.1
while t < C['shove'] - 0.1:
    for m, k in P: put(music, pluck(m, 0.32, 0.55, 0.99), t + k * B / 2, 0.34, 0, C['shove'] - 0.02)
    t += 8 * B
for k in range(3): boing(a + 0.05 + 0.38 * k)
c = C['shove']; swish(c, 0.2, 500, 3000, 0.35); thump(c + 0.14, 0.8, 90, 0.2); swish(c + 0.24, 0.28, 500, 3000, 0.3); thump(c + 0.52, 0.8, 90, 0.2); boing(c + 0.76, 0.2); slam(c + 1.15)
scuffle(C['inside'] + 0.1, LN['w4'] - 0.05); scuffle(LN['w4'], END['w5'], 0.4); scuffle(END['w5'] + 0.05, C['reveal'] - 0.12)
c = C['reveal']; thump(c, 0.5, 110, 0.2); creak(c)
for k, m in enumerate((60, 64, 67, 72, 76, 79, 84, 88)): put(music, pluck(m, 1.8, 0.9), c + 0.12 + k * 0.055, 0.3)
for k in range(8): ding(c + 0.6 + k * 0.09, 91 + (k * 7) % 12, 0.04)
put(music, pluck(68, 0.9, 0.5), c + 1.0, 0.24); put(music, pluck(67, 1.2, 0.5), c + 1.2, 0.24)
c = C['again']; swish(c, 0.22, 700, 5000, 0.4); slam(c + 0.32); scuffle(C['inside2'] + 0.15, C['reveal2'] - 0.1)
c = C['reveal2']; creak(c)
for k, m in enumerate((79, 76, 72, 67, 63, 60)): put(music, pluck(m, 1.0, 0.5), c + 0.12 + k * 0.09, 0.28)
for k, m in enumerate((64, 60, 57)): put(music, pluck(m, 1.6, 0.3), LN['w8'] + 0.1 + k * 0.45, 0.22, 0, C['stage2'])
# ---- back on stage: old and new
swish(C['stage2'], 0.7, 300, 2600, 0.4); tune(C['stage2'] + 0.35, C['old'], B, g=0.22)
for k, m in enumerate((64, 60, 57)): put(music, pluck(m, 1.3, 0.25), C['old'] + 0.1 + k * 0.3, 0.26)
swish(C['zoom'], 0.45, 500, 3000, 0.25); swish(LN['d3'], 0.5, 2000, 6000, 0.13); swish(C['new'] + 0.05, 0.45, 2500, 9000, 0.3)
for k, m in enumerate((72, 76, 79, 84, 88)): put(music, pluck(m, 1.2, 0.9), C['new'] + 0.25 + k * 0.07, 0.24)
a = int(C['moves'] * SR); keep = music.copy(); beat_box(C['moves'], C['switch'], C['switch']); add = music - keep; music = keep + add * 0.5
for i in range(4): swish(C['moves'] + i * B * 2.5, 0.2, 900, 5000, 0.16)
tune(C['switch'] + 0.1, C['hers'], B, g=0.16, mel=False)
for t, u in ((C['flip'] + 0.06, 0), (C['flip'] + 0.71, 1), (C['flip'] + 1.36, 0)): click(t, u); ding(t + 0.05, 84 if u else 91, 0.07)
n_ = int((LN['d6'] + V['d6']['d'] * 0.9 - C['mash']) * 5.2)
for i in range(n_ + 1): click(C['mash'] + i / 5.2, i % 2 == 0, 0.16 if C['mash'] + i / 5.2 > LN['d6'] - 0.1 else 0.42); boing(C['mash'] + i / 5.2 - 0.12, 0.05)
for k in range(3): boing(C['hop'] + 0.05 + 0.4 * k)
for k in range(2): boing(C['art'] + 0.35 * k)
tune(C['hop'] + 1.35, C['load'], B, g=0.16)
for k in range(5): boing(C['load'] + k / 2.4, 0.1)
for k in range(12): u = k * 0.19; put(sfx, sq(midi(72 + k), midi(72 + k), 0.06) * np.exp(-tt(0.06) * 30), C['load'] + 0.2 + u, 0.05)
tune(C['fixed'] + 0.1, LN['e2'] - 0.1, B, g=0.2); [swish(C['fixed'] + k * 0.15, 0.17, 1100, 4200, 0.2) for k in range(3)]; [(knock(LN['e0a'] + 0.5 + k * 0.2, 2600, 0.3), knock(LN['e0a'] + 0.57 + k * 0.2, 3100, 0.25)) for k in range(2)]; boing(C['end'] + 0.05); boing(C['end'] + 0.5)
for k, m in enumerate((67, 64, 60, 55)): put(music, pluck(m, 1.8, 0.3, 0.996), LN['e4'] + 0.1 + k * B * 0.9, 0.28, 0, C['black'] + 0.1)
# ---- the other half
t = C['close'] + 0.28; knock(t, 620, 0.55); knock(t + 0.2, 760, 0.22); knock(t + 0.38, 900, 0.1)
for k, m in enumerate((60, 64, 67, 72, 76)): put(music, pluck(m, 2.2, 0.6, 0.997), t + 0.45 + k * 0.045, 0.34)
# ---- after the end: a quiet round, with a pen writing
def pen(t, d, g=0.05): x = bp(noise(d), 2600, 7800) * np.hanning(int(d * SR)) ** 0.5; x *= 0.55 + 0.45 * np.sin(2 * np.pi * 9 * tt(d)[:len(x)]); put(sfx, x, t, g)
a = C['v1701']; end = T['duration'] - 0.8; i = 0; AR = [[60, 64, 67, 72, 67, 64], [57, 60, 64, 69, 64, 60], [53, 57, 60, 65, 60, 57], [55, 59, 62, 67, 62, 59]]; h = 0.36
while a + i * h < end - 1.4: put(music, pluck(AR[i // 6 % 4][i % 6], 1.7, 0.4, 0.996), a + 0.1 + i * h + rng.normal(0, 0.008), 0.27 if i % 6 else 0.34, (i % 3 - 1) * 0.15); i += 1
for k, m in enumerate((48, 55, 60, 64, 67, 72)): put(music, pluck(m, 2.6, 0.5, 0.997), a + 0.1 + i * h + k * 0.05, 0.34)
for k in range(3): pen(C['v1701'] + 0.5 + k * 0.75, 0.6)
for k in range(4): pen(C['v1702'] + 0.5 + k * 0.75, 0.6)
swish(C['v1701'] + 1.7, 0.5, 2000, 6000, 0.1); [ding(C['v1702'] + 0.55 + k * 0.35, m, 0.07) for k, m in enumerate((79, 84, 88))]
for k in range(3): pen(C['lines'] + 0.25 + k * 0.55, 1.7, 0.055)
# ---- the three of them
for k, v in V.items():
    p = f'audio/lines/{k}.wav'
    if not os.path.exists(p): continue
    with wave.open(p) as w: r = w.getframerate(); y = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
    y = np.interp(np.arange(0, len(y) / r, 1 / SR), np.arange(len(y)) / r, y); i = int(v['t'] * SR); m = min(n - i, len(y)); voice[i:i + m] += y[:m]
env = lfilter([0.0012], [1, -0.9988], np.abs(voice)); env = np.clip(env / (np.percentile(env[env > 1e-4], 70) if (env > 1e-4).any() else 1), 0, 1)
duck = (1 - 0.74 * env)[:, None]
mix = music * 0.62 * duck + sfx * 0.8 * (1 - 0.62 * env)[:, None] + voice[:, None] * 2.0
mix = np.tanh(mix); mix *= 0.89 / abs(mix).max(); print('peak', abs(mix).max().round(2), 'music rms', np.sqrt((music ** 2).mean()).round(3), 'voice rms', np.sqrt((voice[np.abs(voice) > 0.01] ** 2).mean()).round(3) if voice.any() else 0)
with wave.open('audio/mix.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32000).astype(np.int16).tobytes())
