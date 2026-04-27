from fastapi import APIRouter
from app.db import db

router = APIRouter(tags=["health"])

@router.get("/health")
async def health():
    try:
        await db.command("ping")
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}
