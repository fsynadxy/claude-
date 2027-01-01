"""Everything you hear: her lines (audio/lines), a sloppily played ukulele and the noises of each scene -> audio/mix.wav"""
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
    M = [[76, None, 79, 76], [72, 74, None, 72], [69, 72, 77, None], [75, 76, 74, 71]]      # the fourth bar starts on a wrong note
    i = 0
    while t0 + i * beat < t1:
        t = t0 + i * beat + rng.normal(0, 0.014); bar, q = i // 4, i % 4; c = chords[bar % 4]
        if q != 2: strum(c, t, g, False, t1)
        else: strum(c, t, g * 0.7, False, t1, mute=rng.random() < 0.6)
        if q in (1, 3): strum(c, t + beat * 0.56, g * 0.55, True, t1, 0.7)
        if mel and bar % 4 < 4 and M[bar % 4][q]: put(music, pluck(M[bar % 4][q], 1.2, 0.9), t + 0.02, g * 1.5, 0.15, t1)
        i += 1
# ---- room tone and streets
def tone(a, b, f, g, lo=40):
    x = lp(noise(b - a), f); x = x / (abs(x).max() + 1e-9); k = int(0.03 * SR); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k); put(sfx, x, a, g)
tone(C['sleep'], C['walk'], 260, 0.035); tone(C['walk'], C['listen'], 420, 0.085); tone(C['game'], C['soda'], 200, 0.04); tone(C['soda'], C['cake'], 260, 0.03); tone(C['cake'], C['night'], 260, 0.035); tone(C['night'], C['black'], 180, 0.05)
def bird(t, g=0.05):
    for k in range(rng.integers(2, 5)): d = 0.07; x = tt(d); put(sfx, np.sin(2 * np.pi * (3300 + 900 * np.sin(x * 60) + rng.random() * 500) * x) * np.hanning(len(x)), t + k * 0.11, g, rng.uniform(-0.7, 0.7))
for t in np.arange(C['sleep'] + 0.6, C['walk'], 3.1): bird(t, 0.018)
for t in np.arange(C['walk'] + 0.5, C['listen'], 2.3): bird(t, 0.035)
def step_(t, g=0.16): put(sfx, lp(noise(0.07), 700) * np.exp(-tt(0.07) * 60) * 2 + bp(noise(0.07), 1800, 4200) * np.exp(-tt(0.07) * 90) * 0.35, t, g)
for t in np.arange(C['walk'] + 0.1, C['stop'], 4 / 9.5): step_(t)
for t in np.arange(C['back'], C['listen'], 4 / 11.5): step_(t, 0.15)
def car(t, d=3.2, g=0.10): x = lp(noise(d), 500) * np.hanning(int(d * SR)) ** 2; i = int(t * SR); m = min(n - i, len(x)); p = np.linspace(0.15, 0.85, len(x)); sfx[i:i + m, 0] += x[:m] * g * (1 - p[:m]) * 3; sfx[i:i + m, 1] += x[:m] * g * p[:m] * 3
car(C['stop'] + 0.6, 3.0)
# ---- title
strum('C', 0.25, 0.3); put(music, pluck(76, 1.5, 0.9), 0.75, 0.4); put(music, pluck(75, 0.3, 0.9), 1.15, 0.3); put(music, pluck(76, 0.6, 0.9), 1.38, 0.38, 0, C['sleep'] + 0.15)
# ---- asleep, poked
for k, t in enumerate(np.arange(C['sleep'] + 0.05, C['poke'] - 0.3, 1.0)): d = 0.9; put(sfx, bp(noise(d), 350, 1300 if k % 2 else 900) * np.hanning(int(d * SR)) ** 1.5, t, 0.10)
x = tt(0.12); put(sfx, np.sin(2 * np.pi * (620 * np.exp(-x * 14) + 240) * x) * np.exp(-x * 38), C['poke'], 0.55)
# ---- outside: the tune gives up when she does
tune(C['walk'] + 0.15, C['stop'] + 0.05); tune(C['back'] + 0.1, C['listen'], B * 0.72)
# ---- whatever that recording is: a toy keyboard over a tin-can beat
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
o0, o1 = V['c2']['t'] - 0.5, V['c3']['t']
beat_box(C['listen'], o0, o0); beat_box(o1, C['game'], C['game'])
music[int(C['listen'] * SR):int(C['game'] * SR)] *= 0.42
for t in (o0, o1): put(sfx, bp(noise(0.03), 1500, 6000) * np.exp(-tt(0.03) * 160), t, 0.5)
# ---- the game
def sq(f0, f1, d, duty=0.5): x = tt(d); ph = np.cumsum(np.geomspace(f0, f1, len(x))) / SR; return lp(np.where(ph % 1 < duty, 1.0, -1.0), 5200)
def chip(a, die):
    A = [[69, 72, 76, 72], [65, 69, 72, 69], [67, 71, 74, 71], [64, 68, 71, 76]]; i = 0; h = B / 4
    while a + i * h < die: m = A[i // 8 % 4][i % 4]; put(music, sq(midi(m), midi(m), h * 0.8, 0.25) * np.exp(-tt(h * 0.8) * 9), a + i * h, 0.055, 0.1, die); i += 1
    for k in range(int((die - a) / (B / 2))): m = A[k // 4 % 4][0] - 24; put(music, sq(midi(m), midi(m), B * 0.4), a + k * B / 2, 0.06, 0, die)
    u = die - a; put(sfx, sq(300, 760, 0.16), a + u * 0.42, 0.09)
    for k in range(3): put(sfx, np.r_[sq(988, 988, 0.05), sq(1319, 1319, 0.12) * np.exp(-tt(0.12) * 14)], a + u * 0.42 + 0.17 + k * 0.17, 0.045)
    put(sfx, sq(520, 70, 0.5), die, 0.11)
    for k, m in enumerate((64, 60, 57, 52)): put(sfx, sq(midi(m), midi(m), 0.17) * np.exp(-tt(0.17) * 8), die + 0.6 + k * 0.16, 0.07)
chip(C['game'], C['die1']); chip(C['retry'], C['die2'])
# ---- soda: the straw finds the bottom
e = V['e2']['t']; put(sfx, lp(noise(0.25), 1100) * np.hanning(int(0.25 * SR)), C['soda'] + 0.25, 0.25)
for k in range(20): d = 0.035 + rng.random() * 0.04; x = tt(d); put(sfx, np.sin(2 * np.pi * (rng.uniform(260, 900) + 1400 * x) * x) * np.hanning(len(x)) + bp(noise(d), 700, 3000)[:len(x)] * 0.5 * np.hanning(len(x)), e - 1.28 + k * 0.042 + rng.random() * 0.02, 0.26)
for k, t in enumerate((e - 0.4, e + 0.05, e + 0.34, e + 0.5)): x = tt(0.3); put(sfx, sum(np.sin(2 * np.pi * f * x) for f in (1870, 2740, 4130)) * np.exp(-x * 26), t, 0.035)
x = tt(0.16); put(sfx, np.sin(2 * np.pi * (700 + 2600 * x) * x) * np.exp(-x * 30), e + 1.52, 0.4)
# ---- cake
for k, m in enumerate((72, 76, 79, 78)): put(music, pluck(m, 1.0, 0.7), C['cake'] + 0.1 + k * B, 0.34)
strum('F', V['f2']['t'] - 0.75, 0.2)
def chew(t, g): put(sfx, lp(noise(0.16), 900) * np.hanning(int(0.16 * SR)) + bp(noise(0.16), 1500, 4000) * np.hanning(int(0.16 * SR)) * 0.35, t, g)
put(sfx, lp(noise(0.12), 1600) * np.exp(-tt(0.12) * 30) * 2.2, C['bite'], 0.55)
for t in np.arange(C['bite'] + 0.35, V['f3']['t'] - 0.25, 0.3): chew(t, 0.42)
for t in np.arange(V['f3']['t'] + V['f3']['d'] + 0.1, C['note'] - 0.1, 0.32): chew(t, 0.35)
put(sfx, bp(noise(0.16), 1200, 7000) * np.hanning(int(0.16 * SR)), C['note'] - 0.02, 0.4); strum('G7', C['noteEnd'] + 0.1, 0.16, mute=True)
# ---- night
x = tt(C['black'] - C['night']); cr = np.sin(2 * np.pi * 4300 * x) * (np.sin(2 * np.pi * 27 * x) > 0) * (np.sin(2 * np.pi * 0.83 * x) > 0.25); put(sfx, lp(cr, 6000), C['night'], 0.012, 0.5)
for k, m in enumerate((60, 67, 72, 76, 60, 69, 72, 77, 62, 67, 71, 74)): put(music, pluck(m, 2.2, 0.35, 0.996), C['night'] + 0.3 + k * B * 1.16, 0.3, 0.1, C['black'])
# ---- her
for k, v in V.items():
    p = f'audio/lines/{k}.wav'
    if not os.path.exists(p): continue
    with wave.open(p) as w: r = w.getframerate(); y = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
    y = np.interp(np.arange(0, len(y) / r, 1 / SR), np.arange(len(y)) / r, y); i = int(v['t'] * SR); m = min(n - i, len(y)); voice[i:i + m] += y[:m]
env = lfilter([0.0012], [1, -0.9988], np.abs(voice)); env = np.clip(env / (np.percentile(env[env > 1e-4], 70) if (env > 1e-4).any() else 1), 0, 1)
duck = (1 - 0.6 * env)[:, None]
cutn = int(C['black'] * SR); music[cutn:] = 0; sfx[cutn:] = 0          # the end is just a cut
mix = music * 0.62 * duck + sfx * 0.8 * (1 - 0.3 * env)[:, None] + voice[:, None] * 1.5
mix = np.tanh(mix); mix *= 0.89 / abs(mix).max(); print('peak', abs(mix).max().round(2), 'music rms', np.sqrt((music ** 2).mean()).round(3), 'voice rms', np.sqrt((voice[np.abs(voice) > 0.01] ** 2).mean()).round(3) if voice.any() else 0)
with wave.open('audio/mix.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32000).astype(np.int16).tobytes())
