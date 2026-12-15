# Troubleshooting

### `setup.sh`: "not running natively on arm64" / "Rosetta"
In Finder, open Applications → Utilities, select Terminal, press ⌘I and untick **Open using Rosetta**.
Restart Terminal. `uname -m` must print `arm64`.

### `setup.sh`: Python or Homebrew missing
Install Homebrew from https://brew.sh, then re-run `./setup.sh`; it installs `python@3.12`, `ffmpeg` and
`node`. An Intel Python (`/usr/local/bin/python3`) is ignored on purpose.

### `pip` fails building `mlx` / "no matching distribution"
MLX wheels need macOS 14+, an arm64 Python 3.11–3.13 and a native terminal. Check:

```bash
backend/.venv/bin/python -c "import platform,sys; print(platform.machine(), sys.version)"
```

If it does not print `arm64`, delete `backend/.venv` and re-run setup.

### Model download is slow or fails
Downloads come from huggingface.co. Re-running `./setup.sh` resumes partial downloads. Behind a proxy,
set `HTTPS_PROXY`. Set `HF_TOKEN` if you hit anonymous rate limits.

### "Model … is not downloaded" in the app
The app runs offline (`HF_HUB_OFFLINE=1`). Either run the download script:

```bash
backend/.venv/bin/python scripts/download_models.py lite
```

or start once with `ALEX_ONLINE=1 ./start.sh` and click **Download** next to the model selector.

### The cloned voice does not sound like the reference
- Check the transcript (Voice library → voice → *Edit transcript*). It must match the reference audio
  **word for word**; this is the most common cause.
- Use 8–15 s of clean, single-speaker speech without music or reverb. Re-create the voice with a
  different *Max reference length* if the cut lands badly.
- Use the 1.7B model, a temperature of 0.6–0.75, and chunk lengths of 300–500 characters.

### The voice drifts or changes between chunks
Lower the temperature (Advanced sampling), keep the same seed, and avoid very short chunks
(< 120 characters). Chunks of 1–3 sentences give the most stable results.

### A segment fails with "too long … runaway generation" or "too short"
The model sometimes repeats or stops early. Each segment is retried 3 times with different seeds. If it
still fails, the job stops with all other segments saved. Edit the problem sentence (unusual symbols,
long numbers or URLs often cause this: write them out as words), then click **Retry**. Only failed or
missing segments are generated again.

### "Paused: memory pressure stayed critical"
Close memory-heavy apps (browsers with many tabs, Docker, other ML apps), then click **Resume**.
Switch to the 0.6B model if this keeps happening. Completed segments are never lost.

### The app was closed in the middle of a job
Start it again; the job is queued automatically and continues from the last checkpoint.

### FFmpeg errors / no MP3 export
```bash
brew reinstall ffmpeg
```

```bash
ffmpeg -encoders | grep mp3
```

The second command must list `libmp3lame`.

### Port 8765 already in use
Another instance is running, or set another port: `ALEX_PORT=8899 ./start.sh`.

### Reset everything
Stop the app and delete `data/` (database, voices, checkpoints, outputs). Models stay in
`~/.cache/huggingface/hub`; delete the `models--mlx-community--Qwen3-TTS*` folders there to free disk space.

### Speed setting and pitch
Qwen3-TTS has no native speed control, so speed is changed after generation with FFmpeg `atempo`,
which keeps the pitch. Values far from 1.0× may sound processed; 0.85×–1.15× is the transparent range.

### Other devices cannot open `http://<Mac-IP>:8765` (LAN mode)
- Start with `./start.sh --lan`; plain `./start.sh` only listens on the Mac itself.
- Both devices must be on the same network (guest Wi-Fi often isolates devices).
- System Settings → Network → Firewall: allow incoming connections for Python, or turn the firewall off
  to test.
- Use the address printed by `start.sh`. Your Mac's IP can change after a restart.
- "Wrong access key": the key is in `data/access_key.txt` on the Mac.
