from app.db import db
from app.utils import oid, server_now, serialize_doc, serialize_docs
from app.services.audit import log_audit
from app.services.cache import group_cache, session_cache
from app.services.face_recognition import identify_student_from_image

async def resolve_group_student_ids(group_doc: dict):
    if not group_doc:
        return []
    cache_key = f"group_roster:{group_doc['_id']}"
    cached = group_cache.get(cache_key)
    if cached is not None:
        return cached

    student_ids = []
    if group_doc.get("type") == "static":
        student_ids = [str(x) for x in (group_doc.get("student_ids") or [])]
    else:
        filters = group_doc.get("filters", {}) or {}
        q = {"is_active": {"$ne": False}, "primary_type": "student"}
        for key in ["batch", "department", "branch", "semester", "roll"]:
            if key in filters and filters[key] not in (None, "", []):
                q[key] = filters[key]
        student_docs = await db.users.find(q).to_list(length=5000)
        student_ids = [str(d["_id"]) for d in student_docs]

    includes = [str(x) for x in (group_doc.get("include_student_ids") or [])]
    excludes = set(str(x) for x in (group_doc.get("exclude_student_ids") or []))
    roster = []
    seen = set()
    for sid in student_ids + includes:
        if sid not in seen and sid not in excludes:
            seen.add(sid)
            roster.append(sid)

    group_cache.set(cache_key, roster, 300)
    return roster

async def create_session_attendance_snapshot(session_id: str, student_ids: list[str], actor: dict | None = None):
    docs = []
    for sid in student_ids:
        docs.append({
            "session_id": oid(session_id),
            "student_id": oid(sid),
            "status": "absent",
            "marked_at": None,
            "method": None,
            "confidence": None,
            "device_id": None,
            "updated_by": None,
            "created_at": server_now(),
            "updated_at": server_now(),
        })
    if docs:
        await db.session_attendance.insert_many(docs)
    await log_audit("session.snapshot.create", actor, "session_attendance", session_id, {"count": len(docs)})
    return docs

async def start_session(session_id: str, actor: dict | None = None):
    session = await db.sessions.find_one({"_id": oid(session_id)})
    if not session:
        return None, "session_not_found"
    if session.get("status") == "active":
        return serialize_doc(session), None

    group = await db.groups.find_one({"_id": session.get("group_id")})
    roster = await resolve_group_student_ids(group)
    await db.sessions.update_one(
        {"_id": oid(session_id)},
        {"$set": {
            "status": "active",
            "started_at": server_now(),
            "resolved_student_ids": [oid(x) for x in roster],
            "updated_at": server_now(),
        }}
    )
    await create_session_attendance_snapshot(session_id, roster, actor)
    session_cache.invalidate(str(session_id))
    updated = await db.sessions.find_one({"_id": oid(session_id)})
    await log_audit("session.start", actor, "sessions", session_id, {"roster_count": len(roster)})
    return serialize_doc(updated), None

async def end_session(session_id: str, actor: dict | None = None):
    session = await db.sessions.find_one({"_id": oid(session_id)})
    if not session:
        return None
    await db.sessions.update_one(
        {"_id": oid(session_id)},
        {"$set": {"status": "completed", "ended_at": server_now(), "updated_at": server_now()}}
    )
    session_cache.invalidate(str(session_id))
    await log_audit("session.end", actor, "sessions", session_id, {})
    return serialize_doc(await db.sessions.find_one({"_id": oid(session_id)}))

async def mark_attendance(session_id: str, student_id: str, status: str = "present",
                          method: str = "manual", confidence: float | None = None,
                          device_id: str | None = None, actor: dict | None = None):
    session = await db.sessions.find_one({"_id": oid(session_id)})
    if not session:
        return None, "session_not_found"
    if session.get("status") != "active":
        return None, "session_not_active"

    roster = session.get("resolved_student_ids") or []
    if roster and oid(student_id) not in roster:
        return None, "student_not_in_session"

    now = server_now()
    await db.session_attendance.update_one(
        {"session_id": oid(session_id), "student_id": oid(student_id)},
        {"$set": {
            "status": status,
            "marked_at": now,
            "method": method,
            "confidence": confidence,
            "device_id": oid(device_id) if device_id else None,
            "updated_by": oid(actor.get("_id")) if actor else None,
            "updated_at": now,
        }},
        upsert=True
    )
    await log_audit("attendance.mark", actor, "session_attendance", f"{session_id}:{student_id}", {
        "status": status, "method": method, "confidence": confidence, "device_id": device_id
    })
    return serialize_doc(await db.session_attendance.find_one({"session_id": oid(session_id), "student_id": oid(student_id)})), None

async def auto_mark_from_image(session_id: str, group_id: str, image_bytes: bytes, device_id: str | None = None, actor: dict | None = None):
    session = await db.sessions.find_one({"_id": oid(session_id)})
    group = await db.groups.find_one({"_id": oid(group_id)})
    if not session:
        return None, "session_not_found"
    if not group:
        return None, "group_not_found"
    if session.get("status") != "active":
        return None, "session_not_active"

    match, score = await identify_student_from_image(image_bytes)
    if not match:
        return {"message": "unknown_face", "confidence": score}, None
    student_id = match["user_id"]

    row, err = await mark_attendance(
        session_id=session_id,
        student_id=student_id,
        status="present",
        method="face_recognition",
        confidence=score,
        device_id=device_id,
        actor=actor
    )
    if err:
        return {"message": err, "confidence": score}, err
    return {"message": "attendance_marked", "student_id": student_id, "confidence": score, "attendance": row}, None

async def finalize_absent_for_session(session_id: str):
    await db.session_attendance.update_many(
        {"session_id": oid(session_id), "status": "absent"},
        {"$set": {"updated_at": server_now()}}
    )
