#!/usr/bin/env bash
# Makes the voice archive the app downloads, from public models only: build.sh <out.tar.bz2>
# Every input is checksum-pinned, and the result must be exactly the file VoicePacks.kt expects.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); out=$(realpath -m "$1"); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
kt="$here/../../../../../android/app/src/main/java/com/orangeflower/pet/VoicePacks.kt"
base=https://github.com/k2-fsa/sherpa-onnx/releases/download
cd "$work"
python3 -m venv venv && . venv/bin/activate
pip install -q numpy==2.5.3 onnx==1.24.0 onnx-ir==1.2.0 onnxruntime==1.29.0 protobuf==7.36.1 ml-dtypes==0.7.0
curl -fsSL --retry 4 -o m.tar.bz2 $base/tts-models/sherpa-onnx-zipvoice-distill-fp32-zh-en-emilia.tar.bz2
curl -fsSL --retry 4 -o vocoder.onnx $base/vocoder-models/vocos_24khz.onnx
mkdir src pack && tar xjf m.tar.bz2 -C src --strip-components=1 && rm m.tar.bz2
sha256sum -c - <<'SUMS'
bcb3b970e384161c4d634f0bb9e999ff1c471b34c9bc0b1049a5014065ed3cc0  vocoder.onnx
495eca2d5f8a911f5c361bcce5bd55cdd2508ccdd26ce3e9bf1d3c29eb974861  src/encoder.onnx
4510d4f5f049f14ef80207fca695e13c820e2cea61635f402954950bc62b1e3c  src/decoder.onnx
ce98c1afc5f7a20c2484dffdd68a1fff0a4a2cc707328833750c4476c37cdbda  src/tokens.txt
c94b049d970e971acdc2a7e5e7b23ca594222a9d640e417c711f2ad1e7bb7d46  src/lexicon.txt
SUMS
python "$here/quantize.py" src/encoder.onnx pack/encoder.onnx
python "$here/quantize.py" src/decoder.onnx pack/decoder.onnx
python "$here/quantize.py" vocoder.onnx pack/vocoder.onnx
cp src/tokens.txt src/lexicon.txt pack/
mkdir -p "$(dirname "$out")"; python "$here/pack.py" pack "$out"
sha=$(sha256sum "$out" | cut -d' ' -f1)
grep -q "$sha" "$kt" || { echo "::error::$sha is not the voice VoicePacks.kt expects"; exit 1; }
echo "matches VoicePacks.kt"
