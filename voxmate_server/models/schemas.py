from typing import Optional
from pydantic import BaseModel, Field


class EventItem(BaseModel):
    id: Optional[str] = None
    title: str
    time: str = ""                # 服务端默认字段
    start_time: str = ""          # iOS 客户端发送的字段
    type: str = ""
    location: str = ""            # iOS 可能发送，忽略
    notes: str = ""               # iOS 可能发送，忽略


class GenerateRequest(BaseModel):
    events: list[EventItem]
    force: bool = False
    advance_minutes: int = 15     # iOS 会发送，暂用于日志


class AudioItem(BaseModel):
    event_id: str = ""
    event_title: str = ""
    event_time: str = ""
    text: str = ""
    audio_url: str = ""
    cached: bool = False
    error: str = ""


class GenerateResponse(BaseModel):
    audios: list[AudioItem]
