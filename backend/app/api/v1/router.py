"""API v1 router mount."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.companies import router as companies_router
from app.api.v1.meta import router as meta_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(meta_router, tags=["meta"])
api_v1_router.include_router(companies_router, tags=["companies"])
