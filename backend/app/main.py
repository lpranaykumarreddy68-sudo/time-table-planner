"""FastAPI application entrypoint backed by MongoDB Atlas (Vercel zero-config compatible)."""

from contextlib import asynccontextmanager
import logging
import os
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.database import ensure_indexes_once, get_database, get_db
from app.routers import academic, config, exports, substitutions, timetable
from app.seed import seed_sample_data

load_dotenv()

logger = logging.getLogger(__name__)


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    return origins or ["http://127.0.0.1:5173", "http://localhost:5173"]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        db = get_database()
        ensure_indexes_once(db)
    except Exception as exc:
        # Defer DB failures to request time so /, /docs, and /api/health stay reachable
        logger.warning("Startup MongoDB initialization skipped: %s: %s", type(exc).__name__, exc)
    yield


app = FastAPI(
    title="Time Table Planner API",
    description="Conflict-free academic scheduling powered by Google OR-Tools CP-SAT and MongoDB Atlas.",
    version="2.0.0",
    lifespan=lifespan,
)

cors_origins = _parse_cors_origins()
allow_all = cors_origins == ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=not allow_all,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(config.router)
app.include_router(academic.router)
app.include_router(timetable.router)
app.include_router(substitutions.router)
app.include_router(exports.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "ok",
        "service": "Time Table Planner API",
        "version": "2.0.0",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/api/health", tags=["Health"])
def health_check(db: Database = Depends(get_db)):
    try:
        db.client.admin.command("ping")
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "MongoDB Atlas ping failed. Confirm cluster status and Network Access "
                f"IP Allowlist (0.0.0.0/0 for Vercel). ({type(exc).__name__})"
            ),
        )
    return {"status": "ok", "database": db.name}


@app.post("/api/seed", tags=["Utilities"])
def load_sample_data(
    reset: bool = Query(default=False, description="Reset existing collections before seeding"),
    db: Database = Depends(get_db),
):
    summary = seed_sample_data(db, reset=reset)
    return {"message": "Sample college dataset loaded idempotently into MongoDB Atlas.", "summary": summary}
