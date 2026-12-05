from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .. import __version__
from .routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="SubtitleForge",
        version=__version__,
        description="Privacy-first local subtitle processing toolkit.",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    # Local-only tool; CORS is not needed broadly but keep restrictive default.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1",
            "http://localhost",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    app.include_router(router)

    static_dir = Path(__file__).resolve().parent.parent / "web" / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    return app


app = create_app()
