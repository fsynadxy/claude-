#!/usr/bin/env python3
"""调用 Gemini 图像模型（Nano Banana 系列）：参考图 + 提示词 → 生成图。
用法：
  export GEMINI_API_KEY=你的key
  python3 gen_image.py out/walk prompt_walk.txt 16:9 4K character.png pose_guide_walk.png
环境变量：
  GEMINI_MODEL     模型名，默认 gemini-nano-banana-2.1（按你账号里实际可用的名字改）
  GEMINI_ENDPOINT  接口根地址，默认 Google 官方 https://generativelanguage.googleapis.com/v1beta
"""
import sys, os, json, base64, urllib.request

out, prompt_file, aspect, size = sys.argv[1:5]
imgs = sys.argv[5:]
model = os.environ.get("GEMINI_MODEL", "gemini-nano-banana-2.1")
endpoint = os.environ.get("GEMINI_ENDPOINT", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
parts = []
for p in imgs:
    mime = "image/png" if p.lower().endswith(".png") else "image/jpeg"
    parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(open(p, "rb").read()).decode()}})
parts.append({"text": open(prompt_file, encoding="utf-8").read()})
cfg = {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": aspect}}
if size != "-":
    cfg["imageConfig"]["imageSize"] = size
req = urllib.request.Request(
    f"{endpoint}/models/{model}:generateContent",
    data=json.dumps({"contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}).encode(),
    headers={"Content-Type": "application/json", "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")},
)
d = json.load(urllib.request.urlopen(req, timeout=600))
n = 0
for c in d.get("candidates", []):
    for p in c.get("content", {}).get("parts", []):
        blob = p.get("inline_data") or p.get("inlineData")
        if blob:
            ext = ".png" if "png" in (blob.get("mime_type") or blob.get("mimeType", "")) else ".jpg"
            fn = f"{out}_{n}{ext}"
            os.makedirs(os.path.dirname(fn) or ".", exist_ok=True)
            open(fn, "wb").write(base64.b64decode(blob["data"]))
            print("saved", fn)
            n += 1
if n == 0:
    print(json.dumps(d, ensure_ascii=False)[:2000])
