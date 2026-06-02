from fastapi import APIRouter, Query

from models.schemas import (
    EventItem,
    GenerateRequest,
    GenerateResponse,
    AudioItem,
)
from services.reminder import generate_reminders as do_generate
from services.mock_events import get_upcoming_events

router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
def generate_reminders(req: GenerateRequest):
    events = [e.model_dump() for e in req.events]
    results = do_generate(events, force=req.force)
    return GenerateResponse(
        audios=[AudioItem(**r) for r in results]
    )


@router.get("/upcoming")
def upcoming_events(
    hours: int = Query(default=2, ge=1, le=48),
    limit: int = Query(default=20, ge=1, le=50),
):
    events = get_upcoming_events(hours=hours, limit=limit)
    return {"events": events}
