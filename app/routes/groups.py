from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import GroupCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit
from app.services.attendance import resolve_group_student_ids

router = APIRouter(prefix="/groups", tags=["groups"])

@router.get("")
async def list_groups(current_user: dict = Depends(require_permissions("groups.read"))):
    docs = await db.groups.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_group(payload: GroupCreate, current_user: dict = Depends(require_permissions("groups.write"))):
    if not await db.courses.find_one({"_id": oid(payload.course_id)}):
        raise HTTPException(status_code=404, detail="Course not found")
    doc = payload.model_dump()
    doc["course_id"] = oid(payload.course_id)
    doc["faculty_id"] = oid(payload.faculty_id) if payload.faculty_id else None
    doc["student_ids"] = [oid(x) for x in (payload.student_ids or [])]
    doc["created_at"] = server_now()
    doc["updated_at"] = server_now()
    res = await db.groups.insert_one(doc)
    await log_audit("group.create", current_user, "groups", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.groups.find_one({"_id": res.inserted_id}))

@router.get("/{group_id}")
async def get_group(group_id: str, current_user: dict = Depends(require_permissions("groups.read"))):
    doc = await db.groups.find_one({"_id": oid(group_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Group not found")
    return serialize_doc(doc)

@router.put("/{group_id}")
async def update_group(group_id: str, payload: GroupCreate, current_user: dict = Depends(require_permissions("groups.write"))):
    patch = payload.model_dump()
    patch["course_id"] = oid(payload.course_id)
    patch["faculty_id"] = oid(payload.faculty_id) if payload.faculty_id else None
    patch["student_ids"] = [oid(x) for x in (payload.student_ids or [])]
    patch["updated_at"] = server_now()
    res = await db.groups.update_one({"_id": oid(group_id)}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Group not found")
    await log_audit("group.update", current_user, "groups", group_id, patch)
    return serialize_doc(await db.groups.find_one({"_id": oid(group_id)}))

@router.delete("/{group_id}")
async def delete_group(group_id: str, current_user: dict = Depends(require_permissions("groups.write"))):
    res = await db.groups.delete_one({"_id": oid(group_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Group not found")
    await log_audit("group.delete", current_user, "groups", group_id, {})
    return {"message": "deleted"}

@router.get("/{group_id}/resolve")
async def resolve_group(group_id: str, current_user: dict = Depends(require_permissions("groups.read"))):
    doc = await db.groups.find_one({"_id": oid(group_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Group not found")
    students = await resolve_group_student_ids(doc)
    return {"group_id": group_id, "student_ids": students, "count": len(students)}
