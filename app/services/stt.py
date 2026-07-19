import os
from functools import lru_cache
from io import BytesIO

from groq import AsyncGroq


@lru_cache(maxsize=1)
def get_groq_client() -> AsyncGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    return AsyncGroq(api_key=api_key)


async def transcribe_audio_blob(file_bytes: bytes, file_name: str, language_hint: str) -> str:
    client = get_groq_client()
    audio_stream = BytesIO(file_bytes)
    audio_stream.name = file_name or "audio.webm"

    response = await client.audio.transcriptions.create(
        file=audio_stream,
        model="whisper-large-v3-turbo",
        language=language_hint,
    )
    return response.text