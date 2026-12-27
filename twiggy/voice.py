"""Short microphone clips are transcribed only; chat owns all tool execution."""

import os

import httpx2
from fastapi import APIRouter, HTTPException, Request

from twiggy.auth import CurrentUser

router = APIRouter(prefix="/api/genie", tags=["Genie"])
FORMATS = {
    "audio/webm": "webm",
    "audio/mp4": "mp4",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
}


@router.post("/transcribe")
async def transcribe(request: Request, user: CurrentUser) -> dict[str, str]:
    mime = request.headers.get("content-type", "").split(";")[0]
    if mime not in FORMATS:
        raise HTTPException(415, "Unsupported audio format")
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise HTTPException(503, "Voice input needs a Groq API key on the server.")
    clip = bytearray()
    async for chunk in request.stream():
        if len(clip) + len(chunk) > 4_000_000:
            raise HTTPException(413, "Please record a shorter message.")
        clip.extend(chunk)
    if not clip:
        raise HTTPException(422, "No audio recorded.")
    try:
        async with httpx2.AsyncClient(timeout=25) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (f"voice.{FORMATS[mime]}", bytes(clip), mime)},
                data={
                    "model": "whisper-large-v3-turbo",
                    "prompt": "Food ordering in English, Hindi or Hinglish. Preserve dish names and amounts.",
                    "response_format": "verbose_json",
                },
            )
            response.raise_for_status()
            result = response.json()
            text = result["text"].strip()
            segments = result["segments"]
            silent = not segments or all(s["no_speech_prob"] > 0.6 for s in segments)
    except (httpx2.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        raise HTTPException(
            502, "Couldn’t transcribe audio. Try again or type your message."
        ) from None
    if silent or not text or len(text) > 1500:
        raise HTTPException(422, "I couldn’t hear a clear message. Please try again.")
    return {"text": text}
