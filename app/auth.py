from datetime import timedelta, datetime
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRES_MINUTES, GOOGLE_CLIENT_ID, GOOGLE_ALLOWED_DOMAIN
from app.db import db
from app.services.cache import permissions_cache
from app.utils import serialize_doc, oid

bearer_scheme = HTTPBearer(auto_error=True)

def create_access_token(payload: dict) -> str:
    data = payload.copy()
    data["exp"] = datetime.utcnow() + timedelta(minutes=JWT_EXPIRES_MINUTES)
    return jwt.encode(data, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def verify_google_id_token(token: str) -> dict:
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=500, detail="GOOGLE_CLIENT_ID not configured")
    try:
        info = google_id_token.verify_oauth2_token(token, google_requests.Request(), GOOGLE_CLIENT_ID)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid Google ID token")
    email = info.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="Email not present in Google token")
    if GOOGLE_ALLOWED_DOMAIN and not email.lower().endswith("@" + GOOGLE_ALLOWED_DOMAIN.lower()):
        raise HTTPException(status_code=403, detail="Email domain not allowed")
    return info

async def _fetch_user_permissions(user_doc: dict) -> set[str]:
    if not user_doc:
        return set()
    cache_key = str(user_doc["_id"])
    cached = permissions_cache.get(cache_key)
    if cached is not None:
        return set(cached)

    permissions: set[str] = set(user_doc.get("permission_overrides", []) or [])
    if user_doc.get("is_superadmin"):
        permissions.add("*")

    role_links = await db.user_roles.find({"user_id": oid(user_doc["_id"]), "active": True}).to_list(length=50)
    for link in role_links:
        role = await db.roles.find_one({"_id": link["role_id"]})
        if not role:
            continue
        for perm_id in role.get("permission_ids", []) or []:
            perm = await db.permissions.find_one({"_id": perm_id})
            if perm and perm.get("name"):
                permissions.add(perm["name"])
    permissions_cache.set(cache_key, list(permissions), 300)
    return permissions

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)) -> dict:
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    user = await db.users.find_one({"_id": oid(user_id)})
    if not user or user.get("is_active") is False:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    user = serialize_doc(user)
    user["permissions"] = list(await _fetch_user_permissions(user))
    return user

def require_permissions(*required: str):
    async def dependency(current_user: dict = Depends(get_current_user)):
        if current_user.get("is_superadmin"):
            return current_user
        perms = set(current_user.get("permissions", []))
        if "*" in perms:
            return current_user
        if not set(required).issubset(perms):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return dependency
