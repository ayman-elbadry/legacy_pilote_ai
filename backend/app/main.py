import secrets
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.routes import router
from app.api.desktop_demo import router as desktop_router
from app.core.config import get_settings
from app.core.security import UnsafeInput
from app.database.session import database, initialize
from app.repositories.store import Store
from app.services.migration_service import MigrationService
from app.testing.runners import create_runner


def create_app(settings=None):
    cfg = settings or get_settings()
    cfg.prepare()
    engine, sessions = database(cfg)

    @asynccontextmanager
    async def lifespan(app):
        initialize(engine)
        yield
        engine.dispose()

    app = FastAPI(title="LegacyPilot AI", version="0.1.0", lifespan=lifespan)
    app.state.settings = cfg
    app.state.store = Store(sessions)
    app.state.service = MigrationService(cfg, app.state.store)
    app.state.sandbox = create_runner(cfg)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def authentication(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method == "POST":
            origin = request.headers.get("Origin")
            if origin and origin not in cfg.cors_origins:
                return JSONResponse({"detail": "Untrusted browser origin"}, status_code=403)
        if request.url.path.startswith("/api/") and request.method != "OPTIONS" and cfg.api_token:
            expected = "Bearer " + cfg.api_token
            if not secrets.compare_digest(request.headers.get("Authorization", ""), expected):
                return JSONResponse({"detail": "Invalid API token"}, status_code=401)
        return await call_next(request)

    @app.exception_handler(LookupError)
    async def not_found(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400 if isinstance(exc, UnsafeInput) else 409)

    @app.exception_handler(httpx.HTTPError)
    async def remote_error(request, exc):
        return JSONResponse(
            {"detail": "Public repository download failed; check URL, ref and network"}, status_code=502
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request, exc):
        return JSONResponse(
            {"detail": "Unexpected application error; inspect local service logs without sharing secrets"},
            status_code=500,
        )

    @app.get("/health")
    def health():
        return {"status": "ok", "version": "0.1.0"}

    app.include_router(desktop_router)
    app.include_router(router)
    return app


app = create_app()
