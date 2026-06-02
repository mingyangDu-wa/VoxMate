"""
Simulated calendar events for testing and development.
Replace with EventKit / CalDAV data when Mac is ready.
"""
import hashlib
from datetime import datetime, timedelta
from typing import Optional

# Hardcoded mock events — Chinese daily scenarios
_MOCK_EVENTS = [
    {"title": "每日站会", "type": "meeting", "hour": 9, "minute": 30},
    {"title": "产品需求评审", "type": "meeting", "hour": 14, "minute": 0},
    {"title": "下午茶时间", "type": "break", "hour": 15, "minute": 30},
    {"title": "周报提交", "type": "task", "hour": 17, "minute": 0},
    {"title": "健身打卡", "type": "health", "hour": 19, "minute": 0},
    {"title": "给妈妈打电话", "type": "personal", "hour": 20, "minute": 0},
    {"title": "睡前阅读", "type": "habit", "hour": 22, "minute": 30},
    {"title": "团队代码评审", "type": "meeting", "hour": 10, "minute": 30},
    {"title": "午休小憩", "type": "break", "hour": 12, "minute": 30},
    {"title": "学习新框架", "type": "study", "hour": 16, "minute": 0},
]


def _event_id(title: str, dt: datetime) -> str:
    return hashlib.md5(f"{title}{dt.isoformat()}".encode()).hexdigest()[:12]


def _today_at(hour: int, minute: int) -> datetime:
    return datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)


def get_upcoming_events(
    hours: int = 2,
    limit: int = 10,
    reference_time: Optional[datetime] = None,
) -> list[dict]:
    """
    Return mock events within the next `hours` from reference_time (default: now).
    Future: replace with EventKit data.
    """
    now = reference_time or datetime.now()
    cutoff = now + timedelta(hours=hours)

    results = []
    for ev in _MOCK_EVENTS:
        event_time = _today_at(ev["hour"], ev["minute"])
        # If event_time already passed today but within 30 min ago, still include it
        if event_time < now - timedelta(minutes=30):
            continue
        if event_time > cutoff:
            continue

        eid = _event_id(ev["title"], event_time)
        results.append(
            {
                "id": eid,
                "title": ev["title"],
                "time": event_time.isoformat(),
                "type": ev["type"],
            }
        )

    results.sort(key=lambda e: e["time"])
    return results[:limit]


def get_all_events_today() -> list[dict]:
    """Return all mock events for today (used by scheduler)."""
    now = datetime.now()
    results = []
    for ev in _MOCK_EVENTS:
        event_time = _today_at(ev["hour"], ev["minute"])
        eid = _event_id(ev["title"], event_time)
        results.append(
            {
                "id": eid,
                "title": ev["title"],
                "time": event_time.isoformat(),
                "type": ev["type"],
            }
        )
    results.sort(key=lambda e: e["time"])
    return results
