from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import SessionTemplateCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit

router = APIRouter(prefix="/session-templates", tags=["session_templates"])

@router.get("")
async def list_templates(current_user: dict = Depends(require_permissions("session_templates.read"))):
    docs = await db.session_templates.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_template(payload: SessionTemplateCreate, current_user: dict = Depends(require_permissions("session_templates.write"))):
    if not await db.groups.find_one({"_id": oid(payload.group_id)}):
        raise HTTPException(status_code=404, detail="Group not found")
    if not await db.courses.find_one({"_id": oid(payload.course_id)}):
        raise HTTPException(status_code=404, detail="Course not found")
    if not await db.users.find_one({"_id": oid(payload.faculty_id)}):
        raise HTTPException(status_code=404, detail="Faculty not found")
    doc = payload.model_dump()
    doc["course_id"] = oid(payload.course_id)
    doc["faculty_id"] = oid(payload.faculty_id)
    doc["group_id"] = oid(payload.group_id)
    doc["created_at"] = server_now()
    doc["updated_at"] = server_now()
    res = await db.session_templates.insert_one(doc)
    await log_audit("session_template.create", current_user, "session_templates", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.session_templates.find_one({"_id": res.inserted_id}))

@router.get("/{template_id}")
async def get_template(template_id: str, current_user: dict = Depends(require_permissions("session_templates.read"))):
    doc = await db.session_templates.find_one({"_id": oid(template_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Session template not found")
    return serialize_doc(doc)

@router.put("/{template_id}")
async def update_template(template_id: str, payload: SessionTemplateCreate, current_user: dict = Depends(require_permissions("session_templates.write"))):
    patch = payload.model_dump()
    patch["course_id"] = oid(payload.course_id)
    patch["faculty_id"] = oid(payload.faculty_id)
    patch["group_id"] = oid(payload.group_id)
    patch["updated_at"] = server_now()
    res = await db.session_templates.update_one({"_id": oid(template_id)}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Session template not found")
    await log_audit("session_template.update", current_user, "session_templates", template_id, patch)
    return serialize_doc(await db.session_templates.find_one({"_id": oid(template_id)}))

@router.delete("/{template_id}")
async def delete_template(template_id: str, current_user: dict = Depends(require_permissions("session_templates.write"))):
    res = await db.session_templates.delete_one({"_id": oid(template_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Session template not found")
    await log_audit("session_template.delete", current_user, "session_templates", template_id, {})
    return {"message": "deleted"}
