"""FastAPI application entrypoint.

Run:
    cd backend && .venv/bin/python -m uvicorn app.main:app --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    analysis, health, macro, market, providers, watchlist, workspaces,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.db.seed import run_seed
from app.db.session import get_session_factory, init_db
from app.services.ingest_service import IngestService
from app.ws import dashboard_ws, market_ws

logger = logging.getLogger("fx_terminal")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

FRONTEND_NOTICE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>FX Intelligence Terminal</title>
<style>body{font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;background:#16181d;color:#e6e8ec}
.card{max-width:480px;padding:32px;border:1px solid #2a2e36;border-radius:12px;text-align:center}
code{background:#22262e;padding:2px 6px;border-radius:4px}</style></head>
<body><div class="card">
<h2>前端未构建</h2>
<p>后端 API 已就绪，但 <code>frontend/dist</code> 不存在。请在 <code>frontend/</code> 目录运行 <code>npm run build</code> 后刷新页面。</p>
<p>API 文档与健康检查：<code>/api/v1/health</code></p>
</div></body></html>"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging()
    init_db()
    session = get_session_factory()()
    try:
        run_seed(session)
    finally:
        session.close()

    ingest = IngestService(settings)
    ingest.start()
    app.state.ingest = ingest
    logger.info("application started (mode=%s)", settings.data_mode)
    try:
        yield
    finally:
        ingest.stop()
        logger.info("application stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="FX Intelligence Terminal",
        version=settings.app_version,
        lifespan=lifespan,
    )

    allow_all = "*" in settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if allow_all else settings.cors_origin_list,
        allow_credentials=not allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    # REST routers.
    app.include_router(health.router)
    app.include_router(providers.router)
    app.include_router(market.router)
    app.include_router(analysis.router)
    app.include_router(macro.router)
    app.include_router(watchlist.router)
    app.include_router(workspaces.router)

    # WebSockets.
    app.include_router(market_ws.router)
    app.include_router(dashboard_ws.router)

    # Static SPA. Assets are mounted separately; a catch-all serves index.html
    # for client routes. If the frontend has not been built, the fallback page
    # must never prevent the API from starting.
    _PROTECTED_PREFIXES = ("api/", "ws/", "docs", "openapi.json", "redoc", "assets/")

    if DIST_DIR.is_dir() and (DIST_DIR / "index.html").exists():
        assets_dir = DIST_DIR / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str):
            if full_path.startswith(_PROTECTED_PREFIXES):
                return HTMLResponse(FRONTEND_NOTICE, status_code=404)
            return FileResponse(str(DIST_DIR / "index.html"))
    else:
        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str) -> HTMLResponse:
            return HTMLResponse(FRONTEND_NOTICE)

    return app


app = create_app()
