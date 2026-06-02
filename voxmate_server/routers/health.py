from fastapi import APIRouter

from services.llm_engine import DEEPSEEK_API_KEY

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "llm": "deepseek" if DEEPSEEK_API_KEY else "fallback",
        "llm_model": "deepseek-v4-pro" if DEEPSEEK_API_KEY else "template",
    }
