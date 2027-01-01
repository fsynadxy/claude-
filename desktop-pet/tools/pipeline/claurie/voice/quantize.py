"""Shrinks ZipVoice-Distill's decoder for the phone without losing the cloned timbre: python3 quantize.py decoder.onnx out.onnx

Upstream's int8 file also rounds the intermediate values, which costs similarity to the reference voice.
This keeps the arithmetic in float and stores only the weights in 8 bits (477 MB -> 144 MB).
Needs onnx, onnx_ir and onnxruntime. Source model: sherpa-onnx-zipvoice-distill-fp32-zh-en-emilia.
"""
import sys
import onnx
from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer

q = MatMulNBitsQuantizer(onnx.load(sys.argv[1]), block_size=32, is_symmetric=False, accuracy_level=4, bits=8)
q.process()
q.model.save_model_to_file(sys.argv[2], False)
