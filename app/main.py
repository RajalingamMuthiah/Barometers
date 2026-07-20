from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import ensure_indexes, get_database
from app.routers.auth import router as auth_router
from app.routers.counts import router as counts_router
from app.routers.health import router as health_router
from app.routers.inventory import router as inventory_router
from app.routers.voice import router as voice_router


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
SPA_DIR = STATIC_DIR / "app"


@asynccontextmanager
async def lifespan(_: FastAPI):
    await ensure_indexes(get_database())
    yield


app = FastAPI(title="Barometers API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(counts_router, prefix="/api")
app.include_router(health_router, prefix="/api")
app.include_router(inventory_router, prefix="/api")
app.include_router(voice_router, prefix="/api")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
@app.get("/count", include_in_schema=False)
@app.get("/history", include_in_schema=False)
@app.get("/history/{count_id}", include_in_schema=False)
async def root(count_id: str | None = None) -> FileResponse:
    return FileResponse(SPA_DIR / "index.html")