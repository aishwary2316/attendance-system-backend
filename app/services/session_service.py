from datetime import datetime, timedelta, time
from app.db import db
from app.utils import oid, server_now, serialize_doc, serialize_docs
from app.config import DEFAULT_SESSION_DURATION_MINUTES
from app.services.audit import log_audit
from app.services.cache import session_cache
from app.services.attendance import start_session as start_session_service, end_session as end_session_service

async def create_session(payload: dict, actor: dict | None = None):
    now = server_now()
    doc = {
        "template_id": oid(payload.get("template_id")),
        "course_id": oid(payload.get("course_id")),
        "faculty_id": oid(payload.get("faculty_id")),
        "group_id": oid(payload.get("group_id")),
        "start_time": payload.get("start_time") or now,
        "end_time": payload.get("end_time") or (now + timedelta(minutes=payload.get("duration_minutes", DEFAULT_SESSION_DURATION_MINUTES))),
        "status": payload.get("status", "scheduled"),
        "overrides": payload.get("overrides", {}),
        "resolved_student_ids": [],
        "created_at": now,
        "updated_at": now,
    }
    res = await db.sessions.insert_one(doc)
    await log_audit("session.create", actor, "sessions", str(res.inserted_id), doc)
    return serialize_doc(await db.sessions.find_one({"_id": res.inserted_id}))

async def list_sessions(filters: dict | None = None, skip: int = 0, limit: int = 100):
    q = filters or {}
    docs = await db.sessions.find(q).skip(skip).limit(limit).to_list(length=limit)
    return serialize_docs(docs)

async def get_session(session_id: str):
    doc = await db.sessions.find_one({"_id": oid(session_id)})
    return serialize_doc(doc)

async def update_session(session_id: str, patch: dict, actor: dict | None = None):
    patch["updated_at"] = server_now()
    await db.sessions.update_one({"_id": oid(session_id)}, {"$set": patch})
    session_cache.invalidate(str(session_id))
    await log_audit("session.update", actor, "sessions", session_id, patch)
    return await get_session(session_id)

async def delete_session(session_id: str, actor: dict | None = None):
    await db.session_attendance.delete_many({"session_id": oid(session_id)})
    await db.sessions.delete_one({"_id": oid(session_id)})
    session_cache.invalidate(str(session_id))
    await log_audit("session.delete", actor, "sessions", session_id, {})
    return True

async def start_session(session_id: str, actor: dict | None = None):
    return await start_session_service(session_id, actor)

async def end_session(session_id: str, actor: dict | None = None):
    return await end_session_service(session_id, actor)

async def reschedule_session(session_id: str, new_start_time, new_end_time, actor: dict | None = None):
    patch = {"start_time": new_start_time, "end_time": new_end_time, "updated_at": server_now()}
    await db.sessions.update_one({"_id": oid(session_id)}, {"$set": patch})
    await log_audit("session.reschedule", actor, "sessions", session_id, patch)
    return await get_session(session_id)

async def extend_session(session_id: str, extra_minutes: int, actor: dict | None = None):
    session = await db.sessions.find_one({"_id": oid(session_id)})
    if not session:
        return None
    end_time = session.get("end_time") or server_now()
    new_end = end_time + timedelta(minutes=extra_minutes)
    await db.sessions.update_one({"_id": oid(session_id)}, {"$set": {"end_time": new_end, "updated_at": server_now()}})
    await log_audit("session.extend", actor, "sessions", session_id, {"extra_minutes": extra_minutes})
    return await get_session(session_id)

async def generate_from_template(template_id: str, count: int = 10, actor: dict | None = None):
    template = await db.session_templates.find_one({"_id": oid(template_id), "is_active": {"$ne": False}})
    if not template:
        return []
    recurrence = template.get("recurrence", {})
    if recurrence.get("type") != "weekly":
        return []
    start_date = template.get("start_date")
    if not start_date:
        return []
    days_map = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
    desired_days = [days_map[d] for d in recurrence.get("days", []) if d in days_map]
    if not desired_days:
        return []

    time_str = recurrence.get("time", "10:00")
    hour, minute = [int(x) for x in time_str.split(":")[:2]]
    duration = int(recurrence.get("duration_minutes", DEFAULT_SESSION_DURATION_MINUTES))
    from datetime import datetime, timedelta
    cur = start_date if isinstance(start_date, datetime) else datetime.fromisoformat(str(start_date))
    created = []
    while len(created) < count:
        if cur.weekday() in desired_days:
            start_dt = datetime(cur.year, cur.month, cur.day, hour, minute)
            end_dt = start_dt + timedelta(minutes=duration)
            session = {
                "template_id": template["_id"],
                "course_id": template["course_id"],
                "faculty_id": template["faculty_id"],
                "group_id": template["group_id"],
                "start_time": start_dt,
                "end_time": end_dt,
                "status": "scheduled",
                "overrides": {},
                "resolved_student_ids": [],
                "created_at": server_now(),
                "updated_at": server_now(),
            }
            res = await db.sessions.insert_one(session)
            created.append(str(res.inserted_id))
        cur += timedelta(days=1)
    await log_audit("session.generate_from_template", actor, "sessions", str(template_id), {"created_count": len(created)})
    return created
