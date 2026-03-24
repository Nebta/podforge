"""Text-to-Speech service using Azure AI Speech SDK."""

import io
import logging
import math

import azure.cognitiveservices.speech as speechsdk

from app.config import settings

logger = logging.getLogger(__name__)

# Max characters per synthesis request (Azure limit is ~10 min of audio).
# ~5000 chars ≈ 3-4 minutes of speech — safe margin.
MAX_CHUNK_CHARS = 5000


class TTSService:
    """Converts text to speech using Azure Speech Services."""

    def __init__(self):
        self.speech_config = speechsdk.SpeechConfig(
            subscription=settings.speech_key,
            region=settings.speech_region,
        )
        self.speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio16Khz128KBitRateMonoMp3
        )

    def synthesize(self, text: str, language: str = "en") -> bytes:
        """Convert text to MP3 audio bytes.

        Long texts are automatically chunked and concatenated.
        """
        voice = self._get_voice(language)
        chunks = self._chunk_text(text)

        logger.info(
            f"Synthesizing {len(chunks)} chunk(s) with voice '{voice}' "
            f"({len(text)} total chars)"
        )

        audio_parts: list[bytes] = []
        for i, chunk in enumerate(chunks):
            logger.info(f"  Synthesizing chunk {i + 1}/{len(chunks)} ({len(chunk)} chars)")
            audio = self._synthesize_chunk(chunk, voice)
            audio_parts.append(audio)

        return b"".join(audio_parts)

    def _get_voice(self, language: str) -> str:
        """Get the neural voice name for the given language."""
        voices = {
            "en": settings.voice_en,
            "de": settings.voice_de,
        }
        return voices.get(language, settings.voice_en)

    def _chunk_text(self, text: str) -> list[str]:
        """Split text into chunks at paragraph boundaries."""
        if len(text) <= MAX_CHUNK_CHARS:
            return [text]

        paragraphs = text.split("\n\n")
        chunks: list[str] = []
        current_chunk = ""

        for para in paragraphs:
            if len(current_chunk) + len(para) + 2 > MAX_CHUNK_CHARS:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                # If a single paragraph exceeds the limit, split by sentences
                if len(para) > MAX_CHUNK_CHARS:
                    chunks.extend(self._split_long_paragraph(para))
                    current_chunk = ""
                else:
                    current_chunk = para
            else:
                current_chunk = f"{current_chunk}\n\n{para}" if current_chunk else para

        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text[:MAX_CHUNK_CHARS]]

    def _split_long_paragraph(self, text: str) -> list[str]:
        """Split a very long paragraph by sentences."""
        sentences = text.replace(". ", ".\n").split("\n")
        chunks: list[str] = []
        current = ""

        for sentence in sentences:
            if len(current) + len(sentence) + 1 > MAX_CHUNK_CHARS:
                if current:
                    chunks.append(current.strip())
                current = sentence
            else:
                current = f"{current} {sentence}" if current else sentence

        if current.strip():
            chunks.append(current.strip())

        return chunks

    def _synthesize_chunk(self, text: str, voice: str) -> bytes:
        """Synthesize a single chunk of text to MP3 bytes."""
        ssml = self._build_ssml(text, voice)

        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=self.speech_config,
            audio_config=None,  # Output to stream, not speaker
        )

        result = synthesizer.speak_ssml_async(ssml).get()

        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            return result.audio_data
        elif result.reason == speechsdk.ResultReason.Canceled:
            cancellation = result.cancellation_details
            error_msg = f"TTS canceled: {cancellation.reason}"
            if cancellation.error_details:
                error_msg += f" — {cancellation.error_details}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        else:
            raise RuntimeError(f"TTS failed with reason: {result.reason}")

    def _build_ssml(self, text: str, voice: str) -> str:
        """Build SSML markup for better pronunciation and pacing."""
        # Escape XML special characters
        text = (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

        # Add natural pauses at paragraph breaks
        text = text.replace("\n\n", '<break time="600ms"/>\n')
        text = text.replace("\n", '<break time="300ms"/>\n')

        return f"""<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">
  <voice name="{voice}">
    <prosody rate="0%">
      {text}
    </prosody>
  </voice>
</speak>"""
