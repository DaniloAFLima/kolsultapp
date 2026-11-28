"""FastAPI application entrypoint for Gothenburg Consultancy & Broker Radar."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.config import get_app_config, get_runtime_settings
from app.db.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    rt = get_runtime_settings()
    init_db(rt.sqlite_db_path)
    yield


def create_app() -> FastAPI:
    cfg = get_app_config()
    application = FastAPI(
        title=cfg.brand.meta_title,
        description=cfg.brand.meta_description,
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    application.include_router(api_v1_router)

    @application.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
