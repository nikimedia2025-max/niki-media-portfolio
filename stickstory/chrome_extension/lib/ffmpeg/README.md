# ffmpeg.wasm (bundled, used offline)

Used only when Chrome cannot decode the chosen voice or music file (wma, Apple lossless, ac3, amr, mkv…).

- `index.js`, `classes.js`, `worker.js`, … : [@ffmpeg/ffmpeg](https://github.com/ffmpegwasm/ffmpeg.wasm) 0.12.15, MIT licence.
- `ffmpeg-core.js`, `ffmpeg-core.wasm` : @ffmpeg/core 0.12.10 (single thread), a WebAssembly build of FFmpeg,
  GPL-2.0-or-later. Source: https://github.com/ffmpegwasm/ffmpeg.wasm and https://ffmpeg.org
