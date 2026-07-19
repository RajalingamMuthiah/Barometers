import logging

import edge_tts


# edge-tts uses an unofficial upstream endpoint and may break or degrade without notice.
logger = logging.getLogger(__name__)


VOICE_BY_LANGUAGE = {
    "hi": "hi-IN-SwaraNeural",
    "en": "en-US-AriaNeural",
}


async def generate_speech_stream(text: str, language: str) -> bytes | None:
    voice = VOICE_BY_LANGUAGE.get(language, VOICE_BY_LANGUAGE["en"])

    try:
        communicator = edge_tts.Communicate(text=text, voice=voice)
        audio_chunks = bytearray()
        async for chunk in communicator.stream():
            if chunk.get("type") == "audio":
                audio_chunks.extend(chunk.get("data", b""))
    except Exception:
        logger.exception(
            "Text-to-speech generation failed",
            extra={"language": language, "voice": voice},
        )
        return None

    return bytes(audio_chunks) if audio_chunks else None