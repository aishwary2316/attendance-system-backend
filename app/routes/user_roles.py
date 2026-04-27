from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import UserRoleCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit

router = APIRouter(prefix="/user-roles", tags=["user_roles"])

@router.get("")
async def list_user_roles(current_user: dict = Depends(require_permissions("user_roles.read"))):
    docs = await db.user_roles.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_user_role(payload: UserRoleCreate, current_user: dict = Depends(require_permissions("user_roles.write"))):
    if not await db.users.find_one({"_id": oid(payload.user_id)}):
        raise HTTPException(status_code=404, detail="User not found")
    if not await db.roles.find_one({"_id": oid(payload.role_id)}):
        raise HTTPException(status_code=404, detail="Role not found")
    doc = {
        "user_id": oid(payload.user_id),
        "role_id": oid(payload.role_id),
        "scope": payload.scope,
        "start_date": server_now(),
        "end_date": None,
        "active": True,
        "created_at": server_now(),
    }
    res = await db.user_roles.insert_one(doc)
    await log_audit("user_role.create", current_user, "user_roles", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.user_roles.find_one({"_id": res.inserted_id}))

@router.get("/{user_role_id}")
async def get_user_role(user_role_id: str, current_user: dict = Depends(require_permissions("user_roles.read"))):
    doc = await db.user_roles.find_one({"_id": oid(user_role_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="User role not found")
    return serialize_doc(doc)

@router.put("/{user_role_id}")
async def update_user_role(user_role_id: str, payload: UserRoleCreate, current_user: dict = Depends(require_permissions("user_roles.write"))):
    res = await db.user_roles.update_one({"_id": oid(user_role_id)}, {"$set": {"user_id": oid(payload.user_id), "role_id": oid(payload.role_id), "scope": payload.scope, "updated_at": server_now()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="User role not found")
    await log_audit("user_role.update", current_user, "user_roles", user_role_id, payload.model_dump())
    return serialize_doc(await db.user_roles.find_one({"_id": oid(user_role_id)}))

@router.delete("/{user_role_id}")
async def delete_user_role(user_role_id: str, current_user: dict = Depends(require_permissions("user_roles.write"))):
    res = await db.user_roles.delete_one({"_id": oid(user_role_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="User role not found")
    await log_audit("user_role.delete", current_user, "user_roles", user_role_id, {})
    return {"message": "deleted"}
