from app.db import db
from app.utils import oid, server_now, serialize_doc, serialize_docs
from app.services.audit import log_audit
from app.services.cache import permissions_cache

DEFAULT_ROLE_MAP = {
    "student": "student",
    "faculty": "faculty",
    "admin": "admin",
    "superadmin": "superadmin",
}

async def get_role_by_name(role_name: str):
    return await db.roles.find_one({"name": role_name})

async def attach_default_role(user_id, primary_type: str):
    role_name = DEFAULT_ROLE_MAP.get(primary_type)
    if not role_name:
        return None
    role = await get_role_by_name(role_name)
    if not role:
        return None
    existing = await db.user_roles.find_one({"user_id": oid(user_id), "role_id": role["_id"], "active": True})
    if existing:
        return existing
    doc = {
        "user_id": oid(user_id),
        "role_id": role["_id"],
        "scope": {},
        "start_date": server_now(),
        "end_date": None,
        "active": True,
        "created_at": server_now(),
    }
    await db.user_roles.insert_one(doc)
    permissions_cache.invalidate(str(user_id))
    return doc

async def create_user(payload: dict, primary_type: str, actor: dict | None = None):
    data = {
        "name": payload.get("name"),
        "email": payload.get("email"),
        "contact": payload.get("contact"),
        "roll": payload.get("roll"),
        "idCode": payload.get("idCode"),
        "batch": payload.get("batch"),
        "department": payload.get("department"),
        "branch": payload.get("branch"),
        "designation": payload.get("designation"),
        "primary_type": primary_type,
        "is_active": payload.get("is_active", True),
        "permission_overrides": payload.get("permission_overrides", []),
        "face_embeddings": payload.get("face_embeddings", []),
        "image_root": payload.get("image_root"),
        "meta": payload.get("meta", {}),
        "created_at": server_now(),
        "updated_at": server_now(),
    }
    if data["email"]:
        existing = await db.users.find_one({"email": data["email"]})
        if existing:
            return None, "email_exists"
    if data.get("roll"):
        existing_roll = await db.users.find_one({"roll": data["roll"]})
        if existing_roll:
            return None, "roll_exists"
    if data.get("idCode"):
        existing_code = await db.users.find_one({"idCode": data["idCode"]})
        if existing_code:
            return None, "idCode_exists"
    result = await db.users.insert_one(data)
    uid = result.inserted_id
    await attach_default_role(uid, primary_type)
    permissions_cache.invalidate(str(uid))
    await log_audit(f"{primary_type}.create", actor, "users", str(uid), {"email": data["email"]})
    return serialize_doc(await db.users.find_one({"_id": uid})), None

async def list_users(primary_type: str | None = None, skip: int = 0, limit: int = 100):
    q = {}
    if primary_type:
        q["primary_type"] = primary_type
    docs = await db.users.find(q).skip(skip).limit(limit).to_list(length=limit)
    return serialize_docs(docs)

async def get_user(user_id: str):
    doc = await db.users.find_one({"_id": oid(user_id)})
    return serialize_doc(doc)

async def update_user(user_id: str, patch: dict, actor: dict | None = None):
    patch["updated_at"] = server_now()
    res = await db.users.update_one({"_id": oid(user_id)}, {"$set": patch})
    if res.matched_count == 0:
        return None
    permissions_cache.invalidate(str(user_id))
    await log_audit("user.update", actor, "users", user_id, patch)
    return serialize_doc(await db.users.find_one({"_id": oid(user_id)}))

async def delete_user(user_id: str, actor: dict | None = None):
    doc = await db.users.find_one({"_id": oid(user_id)})
    if not doc:
        return False
    await db.users.delete_one({"_id": oid(user_id)})
    await db.user_roles.delete_many({"user_id": oid(user_id)})
    permissions_cache.invalidate(str(user_id))
    await log_audit("user.delete", actor, "users", user_id, {"email": doc.get("email")})
    return True

async def set_permission_overrides(user_id: str, permissions: list[str], actor: dict | None = None):
    await db.users.update_one(
        {"_id": oid(user_id)},
        {"$set": {"permission_overrides": permissions, "updated_at": server_now()}}
    )
    permissions_cache.invalidate(str(user_id))
    await log_audit("user.permissions.override", actor, "users", user_id, {"permission_overrides": permissions})
    return await get_user(user_id)

async def grant_role_to_user(user_id: str, role_id: str, actor: dict | None = None):
    existing = await db.user_roles.find_one({"user_id": oid(user_id), "role_id": oid(role_id), "active": True})
    if existing:
        return serialize_doc(existing)
    doc = {
        "user_id": oid(user_id),
        "role_id": oid(role_id),
        "scope": {},
        "start_date": server_now(),
        "end_date": None,
        "active": True,
        "created_at": server_now(),
    }
    res = await db.user_roles.insert_one(doc)
    permissions_cache.invalidate(str(user_id))
    await log_audit("user.role.grant", actor, "user_roles", str(res.inserted_id), {"user_id": user_id, "role_id": role_id})
    return serialize_doc(await db.user_roles.find_one({"_id": res.inserted_id}))

async def revoke_role_from_user(user_id: str, role_id: str, actor: dict | None = None):
    await db.user_roles.update_many(
        {"user_id": oid(user_id), "role_id": oid(role_id)},
        {"$set": {"active": False, "end_date": server_now()}}
    )
    permissions_cache.invalidate(str(user_id))
    await log_audit("user.role.revoke", actor, "user_roles", None, {"user_id": user_id, "role_id": role_id})
    return True
