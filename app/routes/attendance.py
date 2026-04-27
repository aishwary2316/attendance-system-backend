from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs, server_now
from app.models.schemas import MarkAttendanceRequest
from app.services.audit import log_audit
from app.services.attendance import mark_attendance, auto_mark_from_image, finalize_absent_for_session

router = APIRouter(prefix="/attendance", tags=["attendance"])

@router.get("")
async def list_all(current_user: dict = Depends(require_permissions("attendance.read"))):
    docs = await db.session_attendance.find().to_list(length=2000)
    return serialize_docs(docs)

@router.get("/session/{session_id}")
async def by_session(session_id: str, current_user: dict = Depends(require_permissions("attendance.read"))):
    docs = await db.session_attendance.find({"session_id": oid(session_id)}).to_list(length=2000)
    return serialize_docs(docs)

@router.get("/student/{student_id}")
async def by_student(student_id: str, current_user: dict = Depends(require_permissions("attendance.read"))):
    docs = await db.session_attendance.find({"student_id": oid(student_id)}).to_list(length=2000)
    return serialize_docs(docs)

@router.get("/course/{course_id}")
async def by_course(course_id: str, current_user: dict = Depends(require_permissions("attendance.read"))):
    sessions = await db.sessions.find({"course_id": oid(course_id)}).to_list(length=5000)
    session_ids = [s["_id"] for s in sessions]
    docs = await db.session_attendance.find({"session_id": {"$in": session_ids}}).to_list(length=5000)
    return serialize_docs(docs)

@router.post("/mark")
async def mark(payload: MarkAttendanceRequest, current_user: dict = Depends(require_permissions("attendance.write"))):
    row, err = await mark_attendance(payload.session_id, payload.student_id, payload.status, payload.method, payload.confidence, payload.device_id, actor=current_user)
    if err:
        raise HTTPException(status_code=400, detail=err)
    return row

@router.patch("/{attendance_id}")
async def update_attendance(attendance_id: str, status: str, current_user: dict = Depends(require_permissions("attendance.write"))):
    res = await db.session_attendance.update_one({"_id": oid(attendance_id)}, {"$set": {"status": status, "updated_at": server_now()}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    await log_audit("attendance.update", current_user, "session_attendance", attendance_id, {"status": status})
    return serialize_doc(await db.session_attendance.find_one({"_id": oid(attendance_id)}))

@router.delete("/{attendance_id}")
async def delete_attendance(attendance_id: str, current_user: dict = Depends(require_permissions("attendance.write"))):
    res = await db.session_attendance.delete_one({"_id": oid(attendance_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Attendance record not found")
    await log_audit("attendance.delete", current_user, "session_attendance", attendance_id, {})
    return {"message": "deleted"}

@router.post("/recognize")
async def recognize(
    session_id: str = Form(...),
    group_id: str = Form(...),
    device_id: str = Form(None),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_permissions("attendance.write")),
):
    image = await file.read()
    result, err = await auto_mark_from_image(session_id, group_id, image, device_id=device_id, actor=current_user)
    if err and err not in (None, ""):
        if isinstance(result, dict):
            return result
        raise HTTPException(status_code=400, detail=err)
    return result

@router.post("/session/{session_id}/finalize")
async def finalize(session_id: str, current_user: dict = Depends(require_permissions("attendance.write"))):
    await finalize_absent_for_session(session_id)
    await log_audit("attendance.finalize", current_user, "session_attendance", session_id, {})
    return {"message": "finalized"}
