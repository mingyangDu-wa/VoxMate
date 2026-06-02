"""Test DeepSeek LLM text generation."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services.llm_engine import event_to_reminder_text, DEEPSEEK_API_KEY

print(f"API key: {'SET' if DEEPSEEK_API_KEY else 'NOT SET'}")
print(f"Mode: {'DeepSeek' if DEEPSEEK_API_KEY else 'Fallback template'}")

for title, etype in [
    ("晨会", "meeting"),
    ("项目评审", "meeting"),
    ("下午茶", "break"),
    ("健身打卡", "health"),
    ("给妈妈打电话", "personal"),
]:
    text = event_to_reminder_text(title, "2026-06-01T10:00", etype)
    print(f"\n[{etype}] {title}")
    print(f"  -> {text}")
