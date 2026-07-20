import logging
from collections import defaultdict, deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from groq import APIError, RateLimitError

from app.models import SpeechToTextResponse, VoiceSpeakInput
from app.services.stt import transcribe_audio_blob
from app.services.tts import generate_speech_stream

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["voice"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024
RATE_LIMIT_MAX_CALLS = 20
RATE_LIMIT_WINDOW_SECONDS = 60
ALLOWED_CONTENT_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/vnd.wave",
    "audio/m4a",
    "audio/mp4",
    "audio/ogg",
    "audio/x-m4a",
    "video/webm",
}
ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".m4a", ".mp4", ".ogg"}
ALLOWED_LANGUAGES = {"en", "hi"}
RATE_LIMIT_STATE: dict[str, deque[float]] = defaultdict(deque)
RATE_LIMIT_LOCK = Lock()


def _extension_from_content_type(content_type: str) -> str:
    if "ogg" in content_type:
        return ".ogg"
    if "wav" in content_type:
        return ".wav"
    if "m4a" in content_type:
        return ".m4a"
    if "mp4" in content_type:
        return ".mp4"
    return ".webm"


def _normalize_audio_content_type(content_type: str) -> str:
    normalized = (content_type or "").lower().strip().split(";", 1)[0].strip()
    if normalized == "audio/x-m4a":
        return "audio/m4a"
    if normalized in {"audio/wave", "audio/vnd.wave"}:
        return "audio/wav"
    if normalized == "video/webm":
        # Some browsers emit WebM audio blobs as video/webm.
        return "audio/webm"
    return normalized


@lru_cache(maxsize=1)
def get_inventory_graph():
    from app.services.inventory_agent import inventory_graph

    return inventory_graph


def _invalid_audio_error(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _rate_limited_error() -> HTTPException:
    return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Please try again later.")


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded_for:
        return forwarded_for
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _check_rate_limit(request: Request) -> None:
    now = datetime.now(timezone.utc).timestamp()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    client_ip = _client_ip(request)

    with RATE_LIMIT_LOCK:
        bucket = RATE_LIMIT_STATE[client_ip]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX_CALLS:
            raise _rate_limited_error()
        bucket.append(now)


@router.post("/transcribe")
async def transcribe_and_parse_voice(
    request: Request,
    file: UploadFile = File(...),
    language: str = Form(default="en"),
):
    # 1. Standard rate limits & structural gatekeeping
    _check_rate_limit(request)

    selected_language = language.strip().lower() or "en"
    if selected_language not in ALLOWED_LANGUAGES:
        raise _invalid_audio_error("Unsupported language. Use 'en' or 'hi'.")

    raw_content_type = (file.content_type or "").lower().strip()
    normalized_content_type = _normalize_audio_content_type(raw_content_type)
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    try:
        form_data = await request.form()
        form_keys = list(form_data.keys())
    except Exception:
        form_keys = []

    logger.info(
        "Incoming voice upload: request_content_type=%s form_keys=%s upload_content_type=%s normalized_content_type=%s filename=%s extension=%s",
        request.headers.get("content-type", ""),
        form_keys,
        raw_content_type,
        normalized_content_type,
        filename,
        extension,
    )

    is_allowed_audio_mime = normalized_content_type in ALLOWED_CONTENT_TYPES
    is_octet_stream_fallback = normalized_content_type == "application/octet-stream" and extension in ALLOWED_AUDIO_EXTENSIONS

    if not is_allowed_audio_mime and not is_octet_stream_fallback:
        raise _invalid_audio_error("Unsupported audio format.")

    from_file_size = getattr(file, "size", None)
    if from_file_size is None:
        current_position = file.file.tell()
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(current_position)
    else:
        file_size = int(from_file_size)

    if file_size > MAX_AUDIO_BYTES:
        raise _invalid_audio_error("Audio file exceeds the 10MB limit.")

    # 2. Get Raw Text via Groq Whisper API
    try:
        file_bytes = await file.read()
        if not file_bytes:
            raise _invalid_audio_error("Audio file is empty.")

        if extension in ALLOWED_AUDIO_EXTENSIONS:
            transcription_file_name = filename
        else:
            fallback_extension = _extension_from_content_type(normalized_content_type)
            transcription_file_name = f"audio{fallback_extension}"

        transcript = await transcribe_audio_blob(
            file_bytes=file_bytes,
            file_name=transcription_file_name,
            language_hint=selected_language,
        )
    except RateLimitError as exc:
        logger.exception("Groq rate limit during transcription")
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit hit, please try again shortly.") from exc
    except APIError as exc:
        logger.exception("Groq API error during transcription")
        message = str(exc).lower()
        if any(fragment in message for fragment in {"empty", "silent", "silence", "no speech", "too short"}):
            raise _invalid_audio_error("Audio appears empty or silent. Please record again.") from exc
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Transcription failed. Please try again.") from exc
    except Exception as exc:
        logger.exception("Unexpected transcription failure")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unable to process audio right now.") from exc
    finally:
        await file.close()

    # 3. Process transcription text through LangGraph Agent Workflow
    try:
        inventory_graph = get_inventory_graph()
        state_input = {"raw_transcript": transcript}
        final_state = await inventory_graph.ainvoke(state_input)
        execution_status = final_state.get("status")
        
        # Prepare data packet to ensure consistent structure for frontend
        extracted_data = {
            "item": final_state.get("item"),
            "qty": final_state.get("qty"),
            "unit": final_state.get("unit"),
            "location": final_state.get("location")
        }

        if execution_status == "COMPLETE":
            return {
                "status": "success",
                "raw_transcript": transcript,
                "data": extracted_data,
                "speak": "Successfully added."
            }

        elif execution_status == "CLARIFY":
            return {
                "status": "clarify",
                "raw_transcript": transcript,
                "data": extracted_data,
                "speak": final_state.get("clarification_prompt", "Could you please clarify the details?")
            }
        else:
            # Fallback if state is neither COMPLETE nor CLARIFY
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Agent failed to resolve execution state.")

    except Exception as exc:
        logger.exception("LangGraph execution failure inside voice router")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to parse structured intent from transcript.")

@router.post("/speak")
async def speak_voice(request: Request, body: VoiceSpeakInput) -> Response:
    _check_rate_limit(request)

    try:
        audio_bytes = await generate_speech_stream(body.text, body.language)
        if audio_bytes is None:
            return Response(status_code=status.HTTP_204_NO_CONTENT)

        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as exc:
        logger.exception("Unexpected text-to-speech failure")
        if isinstance(exc, HTTPException):
            raise
        return Response(status_code=status.HTTP_204_NO_CONTENT)