"""Tests for the article extractor service."""

import pytest
from app.services.extractor import ArticleExtractor, ExtractedArticle


class TestArticleExtractor:
    def setup_method(self):
        self.extractor = ArticleExtractor()

    def test_detect_english(self):
        lang = self.extractor._detect_language(
            "This is a long enough English text to detect the language properly. "
            "It contains multiple sentences with common English words."
        )
        assert lang == "en"

    def test_detect_german(self):
        lang = self.extractor._detect_language(
            "Dies ist ein ausreichend langer deutscher Text, um die Sprache "
            "korrekt zu erkennen. Er enthält mehrere Sätze mit deutschen Wörtern."
        )
        assert lang == "de"

    def test_detect_unsupported_defaults_to_english(self):
        lang = self.extractor._detect_language(
            "Ceci est un texte français suffisamment long pour détecter la langue."
        )
        assert lang == "en"

    def test_detect_empty_defaults_to_english(self):
        lang = self.extractor._detect_language("")
        assert lang == "en"
