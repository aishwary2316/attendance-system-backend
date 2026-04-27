from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import RoleCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit

router = APIRouter(prefix="/roles", tags=["roles"])

@router.get("")
async def list_roles(current_user: dict = Depends(require_permissions("roles.read"))):
    docs = await db.roles.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_role(payload: RoleCreate, current_user: dict = Depends(require_permissions("roles.write"))):
    existing = await db.roles.find_one({"name": payload.name})
    if existing:
        raise HTTPException(status_code=409, detail="Role already exists")
    res = await db.roles.insert_one({"name": payload.name, "description": payload.description, "permission_ids": [], "is_system": False, "created_at": server_now(), "updated_at": server_now()})
    await log_audit("role.create", current_user, "roles", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.roles.find_one({"_id": res.inserted_id}))

@router.get("/{role_id}")
async def get_role(role_id: str, current_user: dict = Depends(require_permissions("roles.read"))):
    doc = await db.roles.find_one({"_id": oid(role_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Role not found")
    return serialize_doc(doc)

@router.put("/{role_id}")
async def update_role(role_id: str, payload: RoleCreate, current_user: dict = Depends(require_permissions("roles.write"))):
    res = await db.roles.update_one({"_id": oid(role_id)}, {"$set": {"name": payload.name, "description": payload.description, "updated_at": server_now()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Role not found")
    await log_audit("role.update", current_user, "roles", role_id, payload.model_dump())
    return serialize_doc(await db.roles.find_one({"_id": oid(role_id)}))

@router.delete("/{role_id}")
async def delete_role(role_id: str, current_user: dict = Depends(require_permissions("roles.write"))):
    role = await db.roles.find_one({"_id": oid(role_id)})
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.get("is_system"):
        raise HTTPException(status_code=400, detail="System roles cannot be deleted")
    await db.roles.delete_one({"_id": oid(role_id)})
    await log_audit("role.delete", current_user, "roles", role_id, {})
    return {"message": "deleted"}

@router.post("/{role_id}/permissions/{permission_id}")
async def add_permission(role_id: str, permission_id: str, current_user: dict = Depends(require_permissions("roles.write"))):
    role = await db.roles.find_one({"_id": oid(role_id)})
    perm = await db.permissions.find_one({"_id": oid(permission_id)})
    if not role or not perm:
        raise HTTPException(status_code=404, detail="Role or permission not found")
    await db.roles.update_one({"_id": oid(role_id)}, {"$addToSet": {"permission_ids": oid(permission_id)}, "$set": {"updated_at": server_now()}})
    await log_audit("role.permission.add", current_user, "roles", role_id, {"permission_id": permission_id})
    return serialize_doc(await db.roles.find_one({"_id": oid(role_id)}))

@router.delete("/{role_id}/permissions/{permission_id}")
async def remove_permission(role_id: str, permission_id: str, current_user: dict = Depends(require_permissions("roles.write"))):
    await db.roles.update_one({"_id": oid(role_id)}, {"$pull": {"permission_ids": oid(permission_id)}, "$set": {"updated_at": server_now()}})
    await log_audit("role.permission.remove", current_user, "roles", role_id, {"permission_id": permission_id})
    return serialize_doc(await db.roles.find_one({"_id": oid(role_id)}))
