import pytest

from app.chunking import chunk_text, estimate_seconds, split_sentences, verify_chunks

LONG = (
    "What if the apocalypse happened tomorrow? Imagine waking up to silence. "
    "Dr. Smith, who worked at the U.S. Geological Survey until 5 p.m. every day, "
    "had warned about this for years; nobody listened, of course, because the data "
    "looked abstract — numbers on a screen, 3.14 percent here, 2.7 percent there. "
) * 40


def test_never_loses_words():
    for size in (80, 200, 400, 800, 1200):
        chunks = chunk_text(LONG, size)
        verify_chunks(LONG, chunks)
        assert all(c.char_count <= size for c in chunks)


def test_sentence_boundaries_preferred():
    text = "First sentence here. Second sentence follows. Third one ends it."
    chunks = chunk_text(text, 45)
    assert [c.text for c in chunks] == ["First sentence here. Second sentence follows.", "Third one ends it."]


def test_abbreviations_and_decimals_not_split():
    s = split_sentences("Dr. Smith paid $3.50 at 5 p.m. today. Then he left.")
    assert s == ["Dr. Smith paid $3.50 at 5 p.m. today.", "Then he left."]


def test_very_long_sentence_split_on_clauses_then_words():
    sentence = ", ".join(["a clause with several words"] * 30) + "."
    chunks = chunk_text(sentence, 100)
    verify_chunks(sentence, chunks)
    assert len(chunks) > 3
    assert all(c.char_count <= 100 for c in chunks)


def test_word_longer_than_limit_is_kept_whole():
    url = "https://example.com/" + "x" * 150
    text = f"Visit {url} now."
    chunks = chunk_text(text, 50)
    verify_chunks(text, chunks)
    assert any(url in c.text for c in chunks)


def test_paragraph_pauses_and_last_chunk():
    chunks = chunk_text("Para one.\n\nPara two.", 400)
    assert len(chunks) == 2
    assert chunks[0].pause_after_ms > 400
    assert chunks[-1].pause_after_ms == 0


def test_verify_detects_loss():
    chunks = chunk_text("one two three. four five.", 400)
    chunks[0].text = "one two."
    with pytest.raises(ValueError):
        verify_chunks("one two three. four five.", chunks)


def test_huge_script_no_limit():
    text = "This is a reasonably long sentence for narration. " * 4000  # ~200k chars
    chunks = chunk_text(text, 400)
    verify_chunks(text, chunks)
    assert estimate_seconds(text) > 3600
