from fastapi import APIRouter

from app.api.v1 import shorten

router = APIRouter()
router.include_router(shorten.router)
