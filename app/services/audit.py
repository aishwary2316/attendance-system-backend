from app.db import db
from app.utils import server_now, serialize_doc
from app.logging_setup import logger

async def log_audit(action: str, actor: dict | None = None, entity_type: str | None = None,
                    entity_id: str | None = None, details: dict | None = None):
    actor_id = None
    actor_email = None
    actor_role = None
    if actor:
        actor_id = str(actor.get("_id")) if actor.get("_id") else None
        actor_email = actor.get("email")
        actor_role = actor.get("primary_type")
    doc = {
        "action": action,
        "actor_id": actor_id,
        "actor_email": actor_email,
        "actor_role": actor_role,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "details": details or {},
        "timestamp": server_now(),
    }
    try:
        await db.audit_logs.insert_one(doc)
    except Exception as e:
        logger.exception(f"audit_log_insert_failed: {e}")
    logger.info(f"{action} | actor={actor_email or actor_id} | entity={entity_type}:{entity_id} | details={details or {}}")
    return serialize_doc(doc)
