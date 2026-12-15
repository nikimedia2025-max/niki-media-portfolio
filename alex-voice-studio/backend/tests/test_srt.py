from app.srt import cues_from_segments, cues_from_words, format_timestamp, render_srt


def test_timestamp_format():
    assert format_timestamp(0) == "00:00:00,000"
    assert format_timestamp(3723.456) == "01:02:03,456"


def test_alignment_cues_cover_segments_and_scale_with_speed():
    segs = [("Hello world. This is a test of subtitles.", 0.0, 4.0), ("Second chunk.", 4.5, 6.0)]
    cues = cues_from_segments(segs, speed=2.0, max_chars=20)
    assert cues[0].start == 0.0
    assert abs(cues[-1].end - 3.0) < 1e-6
    assert all(c.end > c.start for c in cues)
    out = render_srt(cues)
    assert out.startswith("1\n00:00:00,000 --> ")


def test_word_cues():
    words = [{"word": f" w{i}.", "start": i * 0.5, "end": i * 0.5 + 0.4} for i in range(30)]
    cues = cues_from_words(words, max_chars=40, max_seconds=4)
    assert len(cues) > 2
    assert all(c.end - c.start <= 4.5 for c in cues)
