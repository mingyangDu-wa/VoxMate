from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.tts_engine import synthesize

router = APIRouter()


class TTSRequest(BaseModel):
    text: str
    temperature: float = 0.7


class TTSResponse(BaseModel):
    audio_url: str
    text: str


@router.post("/synthesize", response_model=TTSResponse)
def tts_synthesize_endpoint(req: TTSRequest):
    try:
        url = synthesize(req.text, temperature=req.temperature)
        return TTSResponse(audio_url=url, text=req.text)
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
