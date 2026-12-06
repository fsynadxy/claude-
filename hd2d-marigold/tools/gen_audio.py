"""Synthesises the game's music and sound effects with numpy (no samples).

    python3 tools/gen_audio.py

Writes game/assets/audio/: bgm.ogg (seamless 32-bar waltz loop), ambience.ogg
(wind + evening birds), and short wav effects. Needs ffmpeg with libvorbis.
"""
import subprocess
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "game/assets/audio"
SR = 32000
rng = np.random.default_rng(3)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def t_of(dur):
    return np.arange(int(SR * dur)) / SR


# ------------------------------------------------------------------ instruments
def music_box(f, dur=2.2, vel=1.0):
    t = t_of(dur)
    att = 1 - np.exp(-t * 500)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 2.6)
         + 0.32 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 5)
         + 0.16 * np.sin(2 * np.pi * 3.98 * f * t) * np.exp(-t * 9)
         + 0.07 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t * 15))
    return s * att * vel


def harp(f, dur=1.8, vel=1.0):
    t = t_of(dur)
    s = np.zeros_like(t)
    for k in range(1, 8):
        s += (1 / k ** 1.4) * np.sin(2 * np.pi * k * f * t + k) * np.exp(-t * (1.6 + k * 1.1))
    return s * (1 - np.exp(-t * 300)) * vel


def flute(f, dur, vel=1.0):
    t = t_of(dur)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t * 2, 0, 1)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    s = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
    s += 0.03 * rng.standard_normal(len(t)) * np.exp(-t * 8)       # breath
    env = np.clip(t / 0.08, 0, 1) * np.clip((dur - t) / 0.15, 0, 1)
    return s * env * vel


def pad(freqs, dur, vel=1.0):
    t = t_of(dur)
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.12, 0.12):
            for k in range(1, 6):
                s += (1 / k ** 1.6) * np.sin(2 * np.pi * k * (f * 2 ** (det / 12)) * t + rng.random() * 6)
    env = np.clip(t / 0.6, 0, 1) * np.clip((dur - t) / 0.6, 0, 1)
    return s * env * vel / (len(freqs) * 2)


def mix_in(buf, sig, start):
    i = int(start * SR)
    if i >= len(buf):
        return
    n = min(len(sig), len(buf) - i)
    buf[i:i + n] += sig[:n]


# ------------------------------------------------------------------ effects
def comb(x, d, g):
    y = x.copy()
    for s in range(d, len(x), d):
        e = min(s + d, len(x))
        y[s:e] += g * y[s - d:e - d]
    return y


def allpass(x, d, g):
    y = np.zeros_like(x)
    xp = np.concatenate([np.zeros(d), x])
    for s in range(0, len(x), d):
        e = min(s + d, len(x))
        prev = y[s - d:e - d] if s >= d else np.zeros(e - s)
        y[s:e] = -g * x[s:e] + xp[s:e] + g * prev
    return y


def lowpass(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / fc) ** 2), len(x))


def bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] *= 0.05
    return np.fft.irfft(X, len(x))


def reverb(x, wet=0.3, size=1.0):
    ds = [int(SR * s * size) for s in (0.0297, 0.0371, 0.0411, 0.0437)]
    w = sum(comb(x, d, 0.80) for d in ds) / 4
    w = allpass(allpass(w, int(SR * 0.005), 0.7), int(SR * 0.0017), 0.7)
    return x * (1 - wet) + lowpass(w, 5000) * wet


def norm(x, peak=0.85):
    return x / (np.abs(x).max() + 1e-9) * peak


def write_wav(name, x):
    OUT.mkdir(parents=True, exist_ok=True)
    data = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(OUT / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def write_ogg(name, x):
    tmp = OUT / (name + ".tmp.wav")
    write_wav(tmp.name, x)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "libvorbis",
                    "-q:a", "5", str(OUT / name)], check=True)
    tmp.unlink()


# ------------------------------------------------------------------ music
BPM = 84
BEAT = 60 / BPM
BAR = 3 * BEAT
D, Bm, G, A, Fsm = [50, 62, 66, 69], [47, 59, 62, 66], [43, 59, 62, 67], [45, 61, 64, 69], [42, 61, 66, 69]
CHORDS = [D, Bm, G, A, D, Fsm, G, A, Bm, G, D, A, G, A, D, D]
MELODY = [  # (midi, beats) per bar, waltz in D major
    [(78, 2), (76, 1)], [(74, 1), (78, 1), (83, 1)], [(81, 2), (79, 1)], [(76, 3)],
    [(78, 1), (81, 1), (86, 1)], [(85, 2), (81, 1)], [(83, 1), (81, 1), (79, 1)], [(76, 2), (73, 1)],
    [(74, 1), (78, 1), (83, 1)], [(86, 2), (83, 1)], [(81, 1), (78, 1), (81, 1)], [(76, 2), (73, 1)],
    [(71, 1), (74, 1), (79, 1)], [(73, 1), (76, 1), (81, 1)], [(78, 2), (76, 1)], [(74, 3)],
]


def music_section(variant):
    n = len(CHORDS) * BAR
    buf = np.zeros(int(SR * (n + 3)))
    for b, chord in enumerate(CHORDS):
        t0 = b * BAR
        root, tones = chord[0], chord[1:]
        mix_in(buf, harp(hz(root), 2.2, 0.55), t0)
        mix_in(buf, harp(hz(root + 12), 1.6, 0.18), t0)
        for k, beat in enumerate((1, 2)):
            for j, m in enumerate(tones):
                mix_in(buf, harp(hz(m), 1.4, 0.16), t0 + beat * BEAT + j * 0.018)
        if variant == 1:  # gentle arpeggio in eighths on the second pass
            arp = tones + [tones[0] + 12, tones[1] + 12, tones[2]]
            for k in range(6):
                mix_in(buf, music_box(hz(arp[k] + 12), 1.0, 0.07), t0 + k * BEAT / 2)
        mix_in(buf, pad([hz(m) for m in tones], BAR + 0.4, 0.22), t0)
        tt = t0
        for m, beats in MELODY[b]:
            if variant == 0:
                mix_in(buf, music_box(hz(m), 2.4, 0.42), tt)
            else:
                mix_in(buf, flute(hz(m - 12), beats * BEAT * 0.98, 0.3), tt)
                mix_in(buf, music_box(hz(m), 1.8, 0.12), tt)
            tt += beats * BEAT
    return buf, n


def bgm():
    a, n = music_section(0)
    b, _ = music_section(1)
    loop_len = int(SR * 2 * n)
    full = np.zeros(loop_len * 3 + SR * 4)
    for rep in range(3):
        mix_in(full, a, rep * 2 * n)
        mix_in(full, b, rep * 2 * n + n)
    full = reverb(full, 0.32, 1.3)
    seg = full[loop_len:2 * loop_len]           # middle pass: tails wrap seamlessly
    write_ogg("bgm.ogg", norm(seg, 0.8))
    print(f"bgm.ogg {2 * n:.1f}s loop")


# ------------------------------------------------------------------ ambience
def ambience():
    dur = 24.0
    n = int(SR * dur)
    noise = rng.standard_normal(n + SR)
    wind = lowpass(np.cumsum(noise) * 0.02 - np.convolve(np.cumsum(noise) * 0.02, np.ones(800) / 800, "same"), 600)
    t = np.arange(n + SR) / SR
    wind *= 0.5 + 0.5 * np.sin(2 * np.pi * t / dur * 2) ** 2
    wind = norm(wind, 0.25)
    for _ in range(14):  # evening birds: short chirp phrases
        st = rng.uniform(0.5, dur - 1.0)
        base = rng.uniform(2600, 4200)
        for k in range(int(rng.integers(2, 5))):
            cd = rng.uniform(0.06, 0.12)
            tt = t_of(cd)
            f = base * (1 + 0.35 * np.sin(np.pi * tt / cd)) * rng.uniform(0.9, 1.1)
            ch = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / cd) ** 2 * 0.06
            mix_in(wind, ch, st + k * rng.uniform(0.12, 0.2))
    out = wind[:n].copy()
    xf = SR  # crossfade tail into head for a seamless loop
    fade = np.linspace(0, 1, xf)
    out[:xf] = out[:xf] * fade + wind[n:n + xf] * (1 - fade)
    write_ogg("ambience.ogg", reverb(out, 0.25))


# ------------------------------------------------------------------ sfx
def sfx():
    # footsteps: soft scuffs on stone / grass
    for i, (lo, hi) in enumerate(((250, 1800), (400, 3200))):
        t = t_of(0.12)
        x = bandpass(rng.standard_normal(len(t)), lo, hi) * np.exp(-t * 55) * (1 - np.exp(-t * 900))
        write_wav(f"step{i}.wav", norm(x, 0.5))
    # wooden step for the bridge
    t = t_of(0.16)
    x = (np.sin(2 * np.pi * 180 * t) * 0.6 + bandpass(rng.standard_normal(len(t)), 200, 1500)) * np.exp(-t * 40)
    write_wav("step_wood.wav", norm(x, 0.55))

    # pickup chime
    buf = np.zeros(int(SR * 2.4))
    for k, m in enumerate((86, 90, 93, 98)):
        mix_in(buf, music_box(hz(m), 1.6, 0.6), k * 0.065)
    t = t_of(1.0)
    mix_in(buf, np.sin(2 * np.pi * hz(105) * t) * np.exp(-t * 6) * 0.15, 0.26)
    write_wav("pickup.wav", norm(reverb(buf, 0.35), 0.8))

    # dialogue blip and confirm
    t = t_of(0.045)
    write_wav("blip.wav", norm(np.sin(2 * np.pi * 980 * t) * np.exp(-t * 90) + 0.3 * np.sin(2 * np.pi * 1960 * t) * np.exp(-t * 140), 0.35))
    buf = np.zeros(int(SR * 0.6))
    mix_in(buf, music_box(hz(81), 0.5, 0.5), 0)
    mix_in(buf, music_box(hz(86), 0.5, 0.5), 0.07)
    write_wav("confirm.wav", norm(buf, 0.5))

    # church bell (inharmonic partials)
    t = t_of(6.0)
    f = 294.0
    bell = np.zeros_like(t)
    for ratio, amp, dec in ((0.5, 0.6, 0.5), (1.0, 1.0, 0.8), (1.19, 0.5, 1.1), (1.5, 0.45, 1.3), (2.0, 0.35, 1.6),
                            (2.5, 0.2, 2.2), (2.66, 0.25, 2.4), (3.0, 0.15, 3.0), (4.07, 0.1, 4.0)):
        bell += amp * np.sin(2 * np.pi * f * ratio * t) * np.exp(-t * dec)
    bell *= 1 - np.exp(-t * 800)
    write_wav("bell.wav", norm(reverb(bell, 0.4, 1.6), 0.8))

    # bloom: magical rising arpeggio + pad swell
    buf = np.zeros(int(SR * 6.5))
    notes = [62, 66, 69, 74, 78, 81, 86, 90, 93, 98]
    for k, m in enumerate(notes):
        mix_in(buf, music_box(hz(m), 2.5, 0.5), k * 0.16)
        mix_in(buf, harp(hz(m - 12), 2.0, 0.25), k * 0.16)
    mix_in(buf, pad([hz(62), hz(66), hz(69), hz(74)], 5.5, 0.6), 0.3)
    write_wav("bloom.wav", norm(reverb(buf, 0.45, 1.5), 0.8))

    # soft whoosh for scene transitions
    t = t_of(0.9)
    x = bandpass(rng.standard_normal(len(t)), 300, 2500) * np.sin(np.pi * t / 0.9) ** 2
    write_wav("whoosh.wav", norm(x, 0.35))


if __name__ == "__main__":
    sfx()
    ambience()
    bgm()
