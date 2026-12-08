"""FastAPI application factory and entrypoint for IntraSocial REST API."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth_routes import router as auth_router
from app.api.message_routes import router as message_router
from app.api.post_routes import router as post_router
from app.api.user_routes import router as user_router
from app.config import get_settings
from app.core.exceptions import IntraSocialError
from app.db.database import DatabaseManager


def create_app(db_path: Optional[Path] = None) -> FastAPI:
    """Create and configure the IntraSocial FastAPI application."""
    settings = get_settings()
    target_db_path = Path(db_path) if db_path is not None else settings.resolved_db_path
    db_manager = DatabaseManager(target_db_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if "change-this" in settings.jwt_secret_key or "insecure" in settings.jwt_secret_key:
            logging.getLogger("uvicorn.error").warning(
                "SECURITY WARNING: Default JWT_SECRET_KEY detected. Update JWT_SECRET_KEY in .env before LAN deployment."
            )
        app.state.db_manager = db_manager
        await db_manager.initialize()
        yield

    app = FastAPI(
        title=f"{settings.app_name} REST API",
        version="1.0.0",
        description="LAN-based internal social media platform REST API with E2EE private messaging.",
        lifespan=lifespan,
    )
    app.state.db_manager = db_manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(IntraSocialError)
    async def intrasocial_error_handler(_: Request, exc: IntraSocialError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/api/v1/health", tags=["System"])
    async def health_check() -> dict:
        return {"status": "ok", "app": settings.app_name, "version": "1.0.0"}

    app.include_router(auth_router)
    app.include_router(user_router)
    app.include_router(post_router)
    app.include_router(message_router)

    return app


app = create_app()
