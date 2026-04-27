from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import PermissionCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit

router = APIRouter(prefix="/permissions", tags=["permissions"])

@router.get("")
async def list_permissions(current_user: dict = Depends(require_permissions("permissions.read"))):
    docs = await db.permissions.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_permission(payload: PermissionCreate, current_user: dict = Depends(require_permissions("permissions.write"))):
    existing = await db.permissions.find_one({"name": payload.name})
    if existing:
        raise HTTPException(status_code=409, detail="Permission already exists")
    res = await db.permissions.insert_one({"name": payload.name, "description": payload.description, "created_at": server_now(), "updated_at": server_now()})
    await log_audit("permission.create", current_user, "permissions", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.permissions.find_one({"_id": res.inserted_id}))

@router.get("/{permission_id}")
async def get_permission(permission_id: str, current_user: dict = Depends(require_permissions("permissions.read"))):
    doc = await db.permissions.find_one({"_id": oid(permission_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Permission not found")
    return serialize_doc(doc)

@router.put("/{permission_id}")
async def update_permission(permission_id: str, payload: PermissionCreate, current_user: dict = Depends(require_permissions("permissions.write"))):
    res = await db.permissions.update_one({"_id": oid(permission_id)}, {"$set": {"name": payload.name, "description": payload.description, "updated_at": server_now()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Permission not found")
    await log_audit("permission.update", current_user, "permissions", permission_id, payload.model_dump())
    return serialize_doc(await db.permissions.find_one({"_id": oid(permission_id)}))

@router.delete("/{permission_id}")
async def delete_permission(permission_id: str, current_user: dict = Depends(require_permissions("permissions.write"))):
    res = await db.permissions.delete_one({"_id": oid(permission_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Permission not found")
    await log_audit("permission.delete", current_user, "permissions", permission_id, {})
    return {"message": "deleted"}
