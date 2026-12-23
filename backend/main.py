from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from database import engine, Base
from routers import auth, profile, exam, ranking, jobs
import models  # noqa: F401 - ensure ORM models are registered before create_all

logger = logging.getLogger("skillsync")
_db_initialized = False


def ensure_db_initialized() -> bool:
    """Create tables once if needed without crashing app import on transient/config DB errors."""
    global _db_initialized
    if _db_initialized:
        return True
    try:
        Base.metadata.create_all(bind=engine)
        _db_initialized = True
        return True
    except Exception as exc:
        logger.error("Database initialization failed: %s", exc)
        return False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_db_initialized()
    yield


app = FastAPI(
    title="SkillSync API",
    version="1.0.0",
    description="AI-Powered Verified Talent Matching Platform — Skills Verified. Talent Found.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(exam.router)
app.include_router(ranking.router)
app.include_router(jobs.router)


@app.get("/")
def root():
    return {
        "message": "SkillSync API is running! 🚀",
        "version": "1.0.0",
        "tagline": "Skills Verified. Talent Found."
    }


@app.get("/health")
def health():
    try:
        ensure_db_initialized()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "api": "SkillSync", "database": "connected"}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "api": "SkillSync",
                "database": "unavailable",
                "detail": str(exc),
            },
        )