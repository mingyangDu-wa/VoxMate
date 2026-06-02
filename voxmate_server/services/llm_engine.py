"""
DeepSeek API — converts calendar events into playful Chinese reminder text.
Uses deepseek-v4-pro model. API key from DEEPSEEK_API_KEY env var.
Falls back to templates if API key is missing or API call fails.
"""
import os
from openai import OpenAI

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-pro")

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL, timeout=15.0)
    return _client


SYSTEM_PROMPT = """你是一个温柔俏皮的语音助手，名叫 VoxMate。你的任务是把用户的日历事件转换成一段口语化的、让人听了心情好的中文提醒语音文本。

要求：
- 语气自然口语化，像是在跟好朋友/家人说话
- 带一点俏皮感，但不过分幼稚
- 点出事件的时间和内容
- 加入恰到好处的鼓励或提醒（如"别忘了哦~"、"记得带上..."）
- 控制在 2-3 句话，不要超过 80 个字
- 不要用"主人"称呼用户，用"你"
- 直接输出提醒文本，不加引号，不加前缀"""


def _fallback_reminder_text(title: str, start_time: str, event_type: str = "") -> str:
    """Fallback template when DeepSeek API is unavailable."""
    time_str = start_time.split("T")[-1][:5] if "T" in start_time else start_time
    type_map = {
        "meeting": f"{time_str}有个{title}要参加哦，记得提前准备好~",
        "break": f"休息时间到啦，{time_str}起来活动一下，{title}！",
        "task": f"别忘了{time_str}要{title}哦，做完会很轻松的呢~",
        "health": f"{time_str}是{title}时间！坚持住，身体最重要~",
        "personal": f"提醒你{time_str}{title}，家人才是真正的宝藏呀",
        "study": f"{time_str}是{title}的时间啦，加油哦，每天进步一点点~",
        "habit": f"{time_str}{title}啦，好习惯要坚持哦",
    }
    return type_map.get(event_type,
        f"温馨提醒：{time_str}有{title}，别忘了哦~")


def event_to_reminder_text(
    title: str,
    start_time: str,
    event_type: str = "",
    persona: str = "俏皮温柔",
) -> str:
    """Convert a calendar event to playful reminder text via DeepSeek."""
    if not DEEPSEEK_API_KEY:
        return _fallback_reminder_text(title, start_time, event_type)

    type_hint = f"，类型是{event_type}" if event_type else ""
    user_prompt = (
        f"事件：{title}{type_hint}\n"
        f"时间：{start_time}\n"
        f"语气风格：{persona}\n"
        f"请生成一条提醒语音文本。"
    )

    try:
        client = _get_client()
        resp = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.8,
            max_tokens=200,
        )
        text = resp.choices[0].message.content.strip()
        text = text.strip(""" "'""")
        return text
    except Exception:
        # API failure → fall back to template
        return _fallback_reminder_text(title, start_time, event_type)


CHAT_SYSTEM_PROMPT = """你是一个温柔俏皮的语音助手，名叫 VoxMate。你在和用户进行轻松的日常对话。

要求：
- 语气自然口语化，像好朋友或家人之间的聊天
- 带一点俏皮感和温度，但不幼稚
- 回复简洁，控制在 2-4 句话，不超过 100 个字
- 如果用户问时间/日程相关的问题，可以适当提醒
- 直接输出回复文本，不加引号，不加前缀"""


def chat_reply(user_message: str) -> str:
    """Generate a chat reply from VoxMate via DeepSeek."""
    if not DEEPSEEK_API_KEY:
        return "抱歉，我暂时连不上大脑，稍后再试试吧~"
    try:
        client = _get_client()
        resp = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": CHAT_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.9,
            max_tokens=300,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return "哎呀，我想了一下但卡住了，再试一次？"
