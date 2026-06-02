import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from routers import health, tts, reminder, chat
from services.scheduler import scheduler_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(scheduler_loop())
    yield
    task.cancel()


app = FastAPI(title="VoxMate Server", version="2.0", lifespan=lifespan)

# CORS — allow all origins during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files — generated audio
app.mount("/static", StaticFiles(directory="static"), name="static")

# Routes
app.include_router(health.router, tags=["health"])
app.include_router(tts.router, prefix="/tts", tags=["tts"])
app.include_router(reminder.router, prefix="/reminder", tags=["reminder"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
