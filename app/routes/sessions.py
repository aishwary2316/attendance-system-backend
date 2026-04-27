from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import SessionCreate
from app.auth import require_permissions
from app.db import db
from app.utils import oid, serialize_doc, serialize_docs
from app.services.session_service import create_session, list_sessions, get_session, update_session, delete_session, start_session, end_session, reschedule_session, extend_session, generate_from_template

router = APIRouter(prefix="/sessions", tags=["sessions"])

@router.get("")
async def list_all(current_user: dict = Depends(require_permissions("sessions.read"))):
    docs = await db.sessions.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create(payload: SessionCreate, current_user: dict = Depends(require_permissions("sessions.write"))):
    return await create_session(payload.model_dump(), actor=current_user)

@router.get("/{session_id}")
async def get_one(session_id: str, current_user: dict = Depends(require_permissions("sessions.read"))):
    doc = await get_session(session_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Session not found")
    return doc

@router.put("/{session_id}")
async def update_one(session_id: str, payload: SessionCreate, current_user: dict = Depends(require_permissions("sessions.write"))):
    patch = payload.model_dump(exclude_none=True)
    if "template_id" in patch: patch["template_id"] = oid(patch["template_id"])
    if "course_id" in patch: patch["course_id"] = oid(patch["course_id"])
    if "faculty_id" in patch: patch["faculty_id"] = oid(patch["faculty_id"])
    if "group_id" in patch: patch["group_id"] = oid(patch["group_id"])
    return await update_session(session_id, patch, actor=current_user)

@router.delete("/{session_id}")
async def delete_one(session_id: str, current_user: dict = Depends(require_permissions("sessions.write"))):
    ok = await delete_session(session_id, actor=current_user)
    if not ok:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"message": "deleted"}

@router.post("/{session_id}/start")
async def start(session_id: str, current_user: dict = Depends(require_permissions("sessions.write"))):
    doc, err = await start_session(session_id, actor=current_user)
    if err:
        raise HTTPException(status_code=404, detail=err)
    return doc

@router.post("/{session_id}/end")
async def end(session_id: str, current_user: dict = Depends(require_permissions("sessions.write"))):
    doc = await end_session(session_id, actor=current_user)
    if not doc:
        raise HTTPException(status_code=404, detail="Session not found")
    return doc

@router.post("/{session_id}/reschedule")
async def reschedule(session_id: str, new_start_time: str, new_end_time: str, current_user: dict = Depends(require_permissions("sessions.write"))):
    return await reschedule_session(session_id, new_start_time, new_end_time, actor=current_user)

@router.post("/{session_id}/extend")
async def extend(session_id: str, extra_minutes: int, current_user: dict = Depends(require_permissions("sessions.write"))):
    doc = await extend_session(session_id, extra_minutes, actor=current_user)
    if not doc:
        raise HTTPException(status_code=404, detail="Session not found")
    return doc

@router.post("/generate-from-template/{template_id}")
async def generate(template_id: str, count: int = 10, current_user: dict = Depends(require_permissions("sessions.write"))):
    items = await generate_from_template(template_id, count=count, actor=current_user)
    return {"created": items}
