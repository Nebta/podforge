"""Article extraction service — fetches a URL and extracts clean article text."""

import logging
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup
from langdetect import detect

try:
    from newspaper import Article
except ImportError:
    from newspaper import Article

logger = logging.getLogger(__name__)


@dataclass
class ExtractedArticle:
    title: str
    text: str
    language: str  # "en" or "de"
    authors: list[str]
    top_image: str | None
    url: str


class ArticleExtractor:
    """Extracts clean article text from a blog URL."""

    SUPPORTED_LANGUAGES = {"en", "de"}

    def extract(self, url: str) -> ExtractedArticle:
        """Fetch and extract article content from the given URL."""
        logger.info(f"Extracting article from: {url}")

        article = self._extract_with_newspaper(url)

        if not article.text or len(article.text.strip()) < 100:
            logger.warning("newspaper3k extraction too short, falling back to BeautifulSoup")
            article = self._extract_with_bs4(url, article)

        lang = self._detect_language(article.text)
        article.language = lang

        logger.info(
            f"Extracted: '{article.title}' ({len(article.text)} chars, lang={lang})"
        )
        return article

    def _extract_with_newspaper(self, url: str) -> ExtractedArticle:
        """Primary extraction using newspaper3k."""
        article = Article(url)
        article.download()
        article.parse()

        return ExtractedArticle(
            title=article.title or "Untitled",
            text=article.text,
            language="en",
            authors=article.authors or [],
            top_image=article.top_image,
            url=url,
        )

    def _extract_with_bs4(
        self, url: str, partial: ExtractedArticle
    ) -> ExtractedArticle:
        """Fallback extraction using BeautifulSoup for tricky sites."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")

        # Remove script, style, nav, footer, header elements
        for tag in soup.find_all(
            ["script", "style", "nav", "footer", "header", "aside", "form"]
        ):
            tag.decompose()

        # Try common article containers
        article_el = (
            soup.find("article")
            or soup.find("div", class_="post-content")
            or soup.find("div", class_="entry-content")
            or soup.find("div", class_="article-body")
            or soup.find("main")
        )

        if article_el:
            paragraphs = article_el.find_all("p")
        else:
            paragraphs = soup.find_all("p")

        text = "\n\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))

        title = partial.title
        if not title or title == "Untitled":
            title_tag = soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else "Untitled"

        return ExtractedArticle(
            title=title,
            text=text or partial.text,
            language="en",
            authors=partial.authors,
            top_image=partial.top_image,
            url=url,
        )

    def _detect_language(self, text: str) -> str:
        """Detect language, defaulting to English if unsupported."""
        try:
            lang = detect(text[:1000])
            if lang in self.SUPPORTED_LANGUAGES:
                return lang
            logger.info(f"Detected unsupported language '{lang}', defaulting to 'en'")
            return "en"
        except Exception:
            return "en"
