"""Tests for the TTS service text chunking."""

from app.services.tts import TTSService, MAX_CHUNK_CHARS


class TestTTSChunking:
    def setup_method(self):
        # We don't initialize Azure SDK here — just test chunking logic
        self.tts = TTSService.__new__(TTSService)

    def test_short_text_single_chunk(self):
        text = "Hello, this is a short article."
        chunks = self.tts._chunk_text(text)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_long_text_splits_at_paragraphs(self):
        para = "A" * 2000
        text = f"{para}\n\n{para}\n\n{para}\n\n{para}"
        chunks = self.tts._chunk_text(text)
        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk) <= MAX_CHUNK_CHARS

    def test_ssml_escapes_special_chars(self):
        ssml = self.tts._build_ssml('Hello <world> & "friends"', "en-US-AndrewMultilingualNeural")
        assert "&lt;" in ssml
        assert "&gt;" in ssml
        assert "&amp;" in ssml
        assert "&quot;" in ssml
