from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import CourseCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.services.audit import log_audit

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get("")
async def list_courses(current_user: dict = Depends(require_permissions("courses.read"))):
    docs = await db.courses.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_course(payload: CourseCreate, current_user: dict = Depends(require_permissions("courses.write"))):
    if await db.courses.find_one({"code": payload.code}):
        raise HTTPException(status_code=409, detail="Course code exists")
    doc = payload.model_dump()
    doc["faculty_id"] = oid(payload.faculty_id) if payload.faculty_id else None
    doc["created_at"] = server_now()
    doc["updated_at"] = server_now()
    res = await db.courses.insert_one(doc)
    await log_audit("course.create", current_user, "courses", str(res.inserted_id), payload.model_dump())
    return serialize_doc(await db.courses.find_one({"_id": res.inserted_id}))

@router.get("/{course_id}")
async def get_course(course_id: str, current_user: dict = Depends(require_permissions("courses.read"))):
    doc = await db.courses.find_one({"_id": oid(course_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Course not found")
    return serialize_doc(doc)

@router.put("/{course_id}")
async def update_course(course_id: str, payload: CourseCreate, current_user: dict = Depends(require_permissions("courses.write"))):
    patch = payload.model_dump()
    patch["faculty_id"] = oid(payload.faculty_id) if payload.faculty_id else None
    patch["updated_at"] = server_now()
    res = await db.courses.update_one({"_id": oid(course_id)}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Course not found")
    await log_audit("course.update", current_user, "courses", course_id, patch)
    return serialize_doc(await db.courses.find_one({"_id": oid(course_id)}))

@router.delete("/{course_id}")
async def delete_course(course_id: str, current_user: dict = Depends(require_permissions("courses.write"))):
    res = await db.courses.delete_one({"_id": oid(course_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Course not found")
    await log_audit("course.delete", current_user, "courses", course_id, {})
    return {"message": "deleted"}
