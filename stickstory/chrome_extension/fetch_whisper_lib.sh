#!/usr/bin/env bash
# Puts the on-device speech-to-text runtime into lib/transformers/ (it is not kept in git).
# Needs Node.js/npm. Run from this folder: bash fetch_whisper_lib.sh
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
(cd "$tmp" && npm pack -q @huggingface/transformers@4.3.2 onnxruntime-web@1.31.0-dev.20260914-8d85527a0 >/dev/null && for f in *.tgz; do mkdir -p "${f%.tgz}" && tar xzf "$f" -C "${f%.tgz}"; done)
mkdir -p lib/transformers
cp "$tmp"/huggingface-transformers-*/package/dist/transformers.min.js lib/transformers/
cp "$tmp"/huggingface-transformers-*/package/LICENSE lib/transformers/LICENSE-transformers.txt
cp "$tmp"/onnxruntime-web-*/package/dist/ort-wasm-simd-threaded.asyncify.mjs "$tmp"/onnxruntime-web-*/package/dist/ort-wasm-simd-threaded.asyncify.wasm lib/transformers/
rm -rf "$tmp"
echo "OK: lib/transformers"
