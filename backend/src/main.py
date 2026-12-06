from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.api.router import api_router
from src.core.config import settings
from src.core.database import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
    except Exception as exc:
        logger.warning("Could not initialize database tables on startup: %s", exc)
    yield


app = FastAPI(
    title="Panoramic Segment API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.get("/")
@app.get("/health")
def root() -> dict[str, str]:
    return {"status": "ok", "message": "Panoramic Segment API is running"}


def main() -> None:
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000)
