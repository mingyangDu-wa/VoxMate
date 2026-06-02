from fastapi import APIRouter, WebSocket
from pydantic import BaseModel

from services.llm_engine import chat_reply
from services.tts_engine import synthesize as tts_synthesize

router = APIRouter()


class ChatSendRequest(BaseModel):
    message: str


@router.post("/send")
def chat_send(req: ChatSendRequest):
    """Receive user text, generate chat reply + TTS audio."""
    text = chat_reply(req.message)
    audio_url = ""
    try:
        audio_url = tts_synthesize(text)
    except Exception:
        pass  # TTS is optional for chat
    return {"text": text, "audio_url": audio_url}


@router.websocket("/ws")
async def websocket_chat(websocket: WebSocket):
    """WebSocket endpoint for real-time chat (placeholder for future streaming)."""
    await websocket.accept()
    while True:
        data = await websocket.receive_json()
        if data.get("type") == "text":
            reply = chat_reply(data["content"])
            await websocket.send_json({"type": "text", "content": reply})
