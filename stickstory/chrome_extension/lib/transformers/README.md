# Nhận lời trên máy (Whisper)

- `transformers.min.js`: Transformers.js 4.3.2 (@huggingface/transformers), Apache-2.0, LICENSE-transformers.txt.
- `ort-wasm-simd-threaded.asyncify.{mjs,wasm}`: ONNX Runtime Web 1.31 (onnxruntime-web), MIT License, Copyright (c) Microsoft Corporation.

Mô hình Whisper (onnx-community/whisper-*_timestamped, MIT) được Chrome tải từ huggingface.co ở lần dùng đầu và lưu trong bộ nhớ đệm của trình duyệt.

Các file thư viện không lưu trong git: chạy `bash fetch_whisper_lib.sh` trong thư mục extension để tải về (cần npm).
File zip phát hành đã có sẵn đủ.
