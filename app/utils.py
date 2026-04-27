from bson import ObjectId
from datetime import datetime
import hashlib
import os
import re

def server_now() -> datetime:
    return datetime.now()

def oid(value):
    if value is None:
        return None
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except Exception:
        return None

def sanitize_filename(name: str) -> str:
    name = os.path.basename(name)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name or "file"

def hash_device_key(raw_key: str, pepper: str) -> str:
    return hashlib.sha256((raw_key + pepper).encode("utf-8")).hexdigest()

def serialize_doc(doc):
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(x) for x in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if isinstance(v, ObjectId):
                out[k] = str(v)
            elif isinstance(v, datetime):
                out[k] = v.isoformat()
            elif isinstance(v, list):
                out[k] = [serialize_doc(i) for i in v]
            elif isinstance(v, dict):
                out[k] = serialize_doc(v)
            else:
                out[k] = v
        return out
    return doc

def serialize_docs(docs):
    return [serialize_doc(d) for d in docs]
