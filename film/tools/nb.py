#!/usr/bin/env python3
"""Nano Banana 2.1 (gemini-nano-banana-2.1) image edit helper via opencode.ai gateway.

usage: nb.py OUT.png "prompt" [--in IMG ...] [--aspect 2:3] [--size 2K]
"""
import argparse, base64, json, sys, time, urllib.request, mimetypes

URL = "https://opencode.ai/inference/google/v1beta/models/gemini-nano-banana-2.1:generateContent"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("prompt")
    ap.add_argument("--in", dest="inputs", action="append", default=[])
    ap.add_argument("--aspect", default=None)
    ap.add_argument("--size", default="2K")
    a = ap.parse_args()
    parts = []
    for p in a.inputs:
        mt = mimetypes.guess_type(p)[0] or "image/png"
        parts.append({"inlineData": {"mimeType": mt, "data": base64.b64encode(open(p, "rb").read()).decode()}})
    parts.append({"text": a.prompt})
    img_cfg = {"imageSize": a.size}
    if a.aspect:
        img_cfg["aspectRatio"] = a.aspect
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"], "imageConfig": img_cfg}}
    data = json.dumps(body).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": "dummy", "User-Agent": "curl/8.5.0"})
            resp = json.load(urllib.request.urlopen(req, timeout=300))
            break
        except Exception as e:
            print("attempt", attempt, "failed:", e, file=sys.stderr)
            if hasattr(e, "read"):
                print(e.read()[:2000], file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    else:
        sys.exit(1)
    texts = []
    for cand in resp.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                raw = base64.b64decode(part["inlineData"]["data"])
                from PIL import Image
                import io
                if a.out.lower().endswith((".jpg", ".jpeg")) and part["inlineData"].get("mimeType") == "image/jpeg":
                    open(a.out, "wb").write(raw)          # keep the model's bytes untouched
                else:
                    Image.open(io.BytesIO(raw)).convert("RGB").save(a.out)
                print("saved", a.out, Image.open(a.out).size, "cost", resp.get("usageMetadata", {}).get("cost"))
                return
            if "text" in part:
                texts.append(part["text"])
    print("NO IMAGE. text:", texts, json.dumps(resp)[:1500], file=sys.stderr)
    sys.exit(2)

if __name__ == "__main__":
    main()
