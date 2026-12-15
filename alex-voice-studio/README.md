# Alex AI Voice Studio

A local, offline, free text-to-speech studio for Apple Silicon Macs. It clones a voice from an
authorised reference recording and narrates scripts of any length with **Qwen3-TTS** running on
Apple's **MLX** framework (Metal GPU). No paid APIs, no account, no cloud inference.

> **Bắt đầu nhanh (Tiếng Việt)**
> 1. Chép file giọng `Alex.mp3` vào `assets/voices/Alex.mp3` (file giọng không được đưa lên Git). Mở Terminal (không dùng Rosetta), vào thư mục `alex-voice-studio`.
> 2. Chạy `./setup.sh`: kiểm tra máy, cài Python/FFmpeg/Node nếu thiếu, tải model (~3,6 GB, chỉ cần mạng ở bước này), rồi tạo thử một câu bằng giọng Alex.
> 3. Chạy `./start.sh`: trình duyệt mở `http://127.0.0.1:8765`.
> 4. Dán kịch bản (không giới hạn độ dài), chọn giọng **Alex**, bấm **Generate narration**. File MP3/WAV/FLAC và phụ đề SRT nằm trong mục *History* và thư mục `data/outputs/`.
> 5. Lần đầu nên kiểm tra transcript của giọng Alex (Voice library → Alex → *Edit transcript*). Transcript càng đúng từng chữ thì giọng clone càng giống.

## Requirements

| | |
|---|---|
| Hardware | Apple Silicon (M1 or newer). Tuned for M1 / 16 GB / 512 GB. |
| OS | macOS 14 Sonoma or newer, native arm64 terminal (not Rosetta) |
| Disk | ~4 GB for the primary model + Whisper, ~6 GB with both TTS models |
| Software | Installed by `setup.sh` through Homebrew if missing: Python ≥ 3.11, FFmpeg, Node.js ≥ 20 |

## Install

Copy your authorised Alex reference recording to `assets/voices/Alex.mp3` first. Voice recordings
are git-ignored, so they never get pushed with the code. Then:

```bash
cd alex-voice-studio
./setup.sh                 # Qwen3-TTS 1.7B (8-bit) + Whisper small
```

Options: `--models lite` (0.6B model only), `--models all` (both TTS models), `--skip-smoke`, `--skip-models`.

What `setup.sh` does, in order:

1. Checks macOS, arm64 (and refuses Rosetta), memory and free disk.
2. Finds or installs Python ≥ 3.11 (arm64), FFmpeg with the MP3 encoder, and Node.js.
3. Creates `backend/.venv` and installs `backend/requirements.txt` (mlx, mlx-audio 0.6.11, FastAPI, …),
   then confirms that MLX can see the Metal GPU.
4. Builds the React interface (`frontend/dist`).
5. Downloads the selected models from Hugging Face into the standard HF cache.
6. Smoke test: transcribes `assets/voices/Alex.mp3` with Whisper to create the default **Alex** voice,
   loads Qwen3-TTS, clones Alex on a test sentence, validates the audio and writes `data/smoke_test.wav`.

## Run

```bash
./start.sh            # http://127.0.0.1:8765 (opens your browser)
```

```bash
./start.sh --dev      # Vite dev server with hot reload on :5173
```

### Open it from other devices by IP address (phone, iPad, Windows PC)

```bash
./start.sh --lan
```

The Terminal prints addresses such as `http://192.168.1.20:8765` and an **access key**. Open that address
on any device on the same Wi-Fi or network and enter the key once (it is remembered for 30 days).
Generation still runs on the Mac; the other devices only use the browser. Notes:

- The key is stored in `data/access_key.txt`. Delete that file to create a new key, or set your own with
  `ALEX_ACCESS_KEY=... ./start.sh --lan`.
- After 5 wrong keys, that device is locked out for one minute.
- The Mac itself (127.0.0.1) never needs the key.
- When macOS asks whether Python may accept incoming network connections, click **Allow**.
- *Reveal in Finder* only appears on the Mac; other devices use **Download**.
- Keep the Mac awake while it works (System Settings → Battery/Energy → prevent automatic sleeping), or run
  `caffeinate -i ./start.sh --lan`.
- This is for your home or office network. Do not forward the port on your router to the internet.

Without `--lan`, the backend binds to `127.0.0.1` only. `start.sh` sets `HF_HUB_OFFLINE=1`, so after setup nothing
leaves your Mac. To download another model from the UI, start with `ALEX_ONLINE=1 ./start.sh`.

## Features

- **Voice cloning** from MP3/WAV/M4A/FLAC. The reference transcript is either pasted by you, or made
  with Whisper. Long clips are trimmed at the last full sentence before the max length (default 15 s),
  so the audio and its transcript always match exactly. You must confirm you are allowed to clone
  the voice.
- **Persistent voice library** (SQLite) with a default voice, editable transcripts and reference playback.
- **Unlimited script length.** Paste text or import **TXT / DOCX**. A sentence-aware chunker
  (abbreviations, decimals and initials handled) splits on sentences, then clauses, then words. It never
  cuts a word, and before queueing it checks that every word of the script is in the chunks, in
  order. If that check fails the job is refused instead of being cut short silently.
- **Configurable chunk length** (80–1200 chars, default 400).
- **Sequential generation** with **a checkpoint after every segment**: each validated chunk is written
  atomically to `data/jobs/<job>/seg_XXXXX.wav` and recorded in SQLite before the next one starts.
- **Validation** of every segment, and again of every checkpoint before merging: empty, NaN/Inf,
  silent, clipped, truncated or runaway audio is rejected. A bad segment is regenerated with a new
  seed (up to 3 attempts).
- **Persistent job queue** with live progress over Server-Sent Events, ETA, **pause / resume /
  cancel / retry**. Jobs that were running when the app quit or crashed are queued again on the next
  start, and only the missing segments are generated.
- **Batch processing**: queue many TXT/DOCX files at once with the same settings.
- **Merging** with paragraph-aware pauses and click-free fades. Segments are streamed to disk, so
  hours of audio never need to fit in RAM.
- **Two-pass EBU R128 loudness normalisation** (−14 / −16 / −19 / −23 LUFS, true peak −1.5 dBTP).
- **Export** as MP3 (192 kbps), WAV (16-bit) or FLAC.
- **Speaking speed** 0.7×–1.4× (the API accepts 0.5–2.0) through FFmpeg `atempo`, which keeps the pitch.
  Qwen3-TTS has no native speed control (mlx-audio's `speed` argument is a documented no-op for this
  model), so the speed change is applied after generation, and SRT timings are scaled to match.
- **SRT subtitles**:
  - *Align* (default): exact segment timings from the checkpoints and the exact script text, with
    timing spread inside each segment by character count.
  - *Whisper*: word timestamps from transcribing the final audio. More precise, but needs one
    extra model load.
- **History** with a waveform player (click to seek), download, SRT, **Reveal in Finder** and
  Outputs-folder buttons.
- **System memory monitor**: macOS memory pressure (`kern.memorystatus_vm_pressure_level`), RAM/swap,
  and MLX active / peak / cache memory.

## Voice consistency across chunks

- Every chunk is conditioned on the **same reference audio and the same exact transcript** (Qwen3-TTS
  in-context cloning: `ref_audio` + `ref_text`). The reference is loaded once per job, and mlx-audio
  caches its encoded speech tokens.
- Every chunk uses the **same seed** and sampling settings. Only retries change the seed.
- The default temperature is 0.7 (the model default is 0.9) for a steadier delivery. You can change it
  under *Advanced sampling*.
- Leading and trailing silence is trimmed from each chunk, then the pauses are added back in a
  consistent way: about 280 ms between sentences and 650 ms between paragraphs.
- Tips: use a clean 8–15 s reference with no music; make sure the transcript is word for word; keep
  chunks between 300 and 500 characters.

## Memory management on a 16 GB M1

- **Only one model is in memory at a time.** Loading Whisper unloads Qwen3-TTS and the other way round.
  The model is also unloaded after 5 minutes of inactivity.
- MLX's buffer cache is capped at 1 GB and cleared after every segment (`mx.clear_cache()`).
- Before each segment the worker checks memory pressure. If the system stays critical, the job is
  paused safely; nothing already generated is lost.
- Expected peak use is roughly 4–5 GB with the 1.7B model and about 3 GB with the 0.6B model (an estimate; the smoke test prints the measured MLX peak on your Mac).

## Models

| ID | Repository | Use |
|---|---|---|
| `qwen3-1.7b` | `mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit` | Primary, best quality |
| `qwen3-0.6b` | `mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit` | Faster draft / low memory |
| `whisper-small` | `mlx-community/whisper-small-asr-fp16` | Reference transcription, Whisper SRT |

Download more later with `backend/.venv/bin/python scripts/download_models.py all`.

## Project layout

```
alex-voice-studio/
├── setup.sh / start.sh
├── assets/voices/Alex.mp3        default voice reference
├── backend/app/
│   ├── main.py        FastAPI routes, SSE, static UI
│   ├── worker.py      sequential queue, checkpoints, merge/export
│   ├── engine.py      MLX engine (Qwen3-TTS + Whisper) and test engine
│   ├── chunking.py    sentence-aware chunker + no-loss verification
│   ├── audio.py       FFmpeg/NumPy: validation, merge, loudnorm, export, peaks
│   ├── srt.py         subtitle alignment / transcription cues
│   ├── voices.py      voice cloning profiles
│   ├── memory.py      memory pressure + MLX memory
│   └── db.py          SQLite schema and queries
├── backend/tests/     pytest suite
├── frontend/          React + TypeScript + Tailwind (Vite)
├── scripts/           download_models.py, smoke_test.py
└── data/              created at runtime: database, voices, checkpoints, outputs
```

## Tests

```bash
cd backend && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q
```

```bash
cd frontend && npm test && npm run typecheck
```

The backend tests use a deterministic stand-in engine (`ALEX_ENGINE=fake`), so they run on any
machine with FFmpeg. They cover chunking with no word loss, audio validation, merging, loudness and
all export formats, SRT, the full job lifecycle, failure → retry from a checkpoint, pause/resume/cancel,
crash recovery, batch import, DOCX import, voice upload/consent/trim and SSE. `setup.sh` runs a real
MLX generation on the Mac.

## Configuration (environment variables)

| Variable | Default | |
|---|---|---|
| `ALEX_HOST` | `127.0.0.1` | Bind address |
| `ALEX_PORT` | `8765` | Port |
| `ALEX_DATA_DIR` | `./data` | Database, voices, checkpoints, outputs |
| `ALEX_DEFAULT_MODEL` | `qwen3-1.7b` | |
| `ALEX_STT_MODEL` | `whisper-small` | or `whisper-turbo` |
| `ALEX_ONLINE` | `0` | `1` lets the app reach Hugging Face to download models |
| `ALEX_ENGINE` | `mlx` | `fake` = synthetic audio for UI development off-Mac |

## Browser extension

The `extension/` folder holds a Chrome/Edge/Brave extension: right-click any selection or page to
narrate it with Alex through the local studio, with background playback and notifications. See
[extension/README.md](extension/README.md).

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for common problems.

## Responsible use

Clone only your own voice or a voice you have explicit permission to use. The app asks for this
confirmation for every new voice.
