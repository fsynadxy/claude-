"""Packs Claurie's voice for the app: python3 pack.py <dir with encoder/decoder/vocoder.onnx, tokens.txt, lexicon.txt> <reference.wav> <out.tar.bz2>

The reference clip is a few seconds of a generated voice (no real person). The archive is the same byte for byte
every time, because the app checks it against a fixed SHA-256.
"""
import bz2, hashlib, io, os, sys, tarfile, wave
import numpy as np
import soundfile as sf

TEXT = "我在听啊。你刚才说，最后一块橘子蛋糕留给我。"
NOTE = """Claurie 的声音（Clau娘 桌宠用）

- 模型：ZipVoice-Distill（k2-fsa，https://github.com/k2-fsa/ZipVoice），由 sherpa-onnx 转成 ONNX，这里把权重压成了 8 位。
  训练数据 Emilia 仅限非商业使用，这个语音包同样请勿商用。
- 声码器：Vocos（https://github.com/gemelo-ai/vocos，MIT），同样压成了 8 位。
- reference.wav：几秒钟由 AI 生成的语音，用来告诉模型她的音色，不是真人录音。
- 合成出来的都是 AI 语音，公开使用时请注明。
"""
src, ref, out = sys.argv[1:4]
x, r = sf.read(ref, dtype="float32"); x = x.mean(1) if x.ndim > 1 else x
n = int(len(x) * 24000 / r); X = np.fft.rfft(x); y = np.fft.irfft(X[: n // 2 + 1], n) * n / len(x)
y *= 0.1 / np.sqrt((y ** 2).mean())
w = io.BytesIO()
with wave.open(w, "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(24000); f.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
files = {k: open(os.path.join(src, k), "rb").read() for k in ("encoder.onnx", "decoder.onnx", "vocoder.onnx", "tokens.txt", "lexicon.txt")}
files.update({"reference.wav": w.getvalue(), "reference.txt": TEXT.encode(), "README.md": NOTE.encode()})
t = io.BytesIO()
with tarfile.open(fileobj=t, mode="w", format=tarfile.USTAR_FORMAT) as tar:
    for k in sorted(files):
        i = tarfile.TarInfo("claurie-voice/" + k); i.size = len(files[k]); i.mode = 0o644; i.mtime = 1798761600; tar.addfile(i, io.BytesIO(files[k]))
b = bz2.compress(t.getvalue(), 9); open(out, "wb").write(b)
print(len(b), hashlib.sha256(b).hexdigest(), "unpacked MB", round(len(t.getvalue()) / 1e6))
