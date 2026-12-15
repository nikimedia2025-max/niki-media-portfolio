import numpy as np

from app import audio


def tone(seconds, sr=24000, amp=0.3):
    t = np.arange(int(seconds * sr)) / sr
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def test_validation_rules():
    sr = 24000
    text = "one two three four five"  # ~2s expected
    assert audio.validate_segment(tone(2.0), sr, text).ok
    assert not audio.validate_segment(np.zeros(sr * 2, np.float32), sr, text).ok  # silent
    assert not audio.validate_segment(tone(40), sr, text).ok                       # runaway
    assert not audio.validate_segment(np.array([], np.float32), sr, text).ok       # empty
    bad = tone(2.0)
    bad[10] = np.nan
    assert not audio.validate_segment(bad, sr, text).ok


def test_trim_silence():
    sr = 24000
    x = np.concatenate([np.zeros(sr), tone(1.0), np.zeros(sr)])
    y = audio.trim_silence(x, sr)
    assert 1.0 <= y.size / sr < 1.3


def test_merge_export_formats(tmp_path):
    sr = 24000
    paths = []
    for i in range(3):
        p = tmp_path / f"s{i}.wav"
        audio.write_wav(p, tone(1.0), sr)
        paths.append(p)
    merged = tmp_path / "m.wav"
    dur = audio.merge_segments(paths, [500, 500, 0], merged, sr)
    assert abs(dur - 4.0) < 0.01
    for fmt in ("mp3", "wav", "flac"):
        res = audio.export_audio(merged, tmp_path / f"out.{fmt}", fmt, target_lufs=-16)
        assert res.size_bytes > 0
        assert abs(res.duration - 4.0) < 0.2
        assert res.loudness_lufs is not None and abs(res.loudness_lufs + 16) < 2.0
    fast = audio.export_audio(merged, tmp_path / "fast.wav", "wav", speed=1.25, normalize=False)
    assert abs(fast.duration - 4.0 / 1.25) < 0.15
    assert len(audio.compute_peaks(merged, 100)) == 100


def test_atempo_chain():
    assert audio.atempo_chain(1.0) == []
    assert audio.atempo_chain(0.25) == ["atempo=0.5", "atempo=0.5000"]
    assert audio.atempo_chain(3.0)[0] == "atempo=2.0"
