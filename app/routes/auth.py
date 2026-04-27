from fastapi import APIRouter, Depends
from app.models.schemas import GoogleLoginRequest
from app.auth import verify_google_id_token, create_access_token, get_current_user
from app.db import db
from app.utils import server_now, serialize_doc
from app.services.user_service import attach_default_role
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/google/login")
async def google_login(payload: GoogleLoginRequest):
    info = await verify_google_id_token(payload.id_token)
    email = info["email"].lower()
    user = await db.users.find_one({"email": email})
    if not user:
        user_doc = {
            "name": info.get("name") or email.split("@")[0],
            "email": email,
            "primary_type": "student",
            "is_active": True,
            "permission_overrides": [],
            "created_at": server_now(),
            "updated_at": server_now(),
        }
        res = await db.users.insert_one(user_doc)
        user = await db.users.find_one({"_id": res.inserted_id})
        await attach_default_role(str(res.inserted_id), "student")
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login_at": server_now(), "updated_at": server_now()}})
    user = await db.users.find_one({"_id": user["_id"]})
    token = create_access_token({"sub": str(user["_id"]), "email": user["email"]})
    await log_audit("auth.google_login", serialize_doc(user), "auth", str(user["_id"]), {})
    return {"access_token": token, "token_type": "bearer", "user": serialize_doc(user)}

@router.get("/me")
async def me(current_user: dict = Depends(get_current_user)):
    return current_user
