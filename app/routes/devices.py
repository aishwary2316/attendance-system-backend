from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import DeviceCreate, DeviceUpdate
from app.auth import require_permissions
from app.db import db
from app.utils import serialize_doc, serialize_docs, server_now, hash_device_key
from app.config import DEVICE_KEY_PEPPER
from app.services.audit import log_audit
import secrets

router = APIRouter(prefix="/devices", tags=["devices"])

def _new_key():
    return secrets.token_urlsafe(24)

@router.get("")
async def list_devices(current_user: dict = Depends(require_permissions("devices.read"))):
    docs = await db.devices.find().to_list(length=1000)
    return serialize_docs(docs)

@router.post("")
async def create_device(payload: DeviceCreate, current_user: dict = Depends(require_permissions("devices.write"))):
    if await db.devices.find_one({"name": payload.name}):
        raise HTTPException(status_code=409, detail="Device already exists")
    raw_key = payload.api_key or _new_key()
    doc = {
        "name": payload.name,
        "location": payload.location,
        "device_id": payload.name,
        "api_key_hash": hash_device_key(raw_key, DEVICE_KEY_PEPPER),
        "status": "offline",
        "last_seen": None,
        "created_at": server_now(),
        "updated_at": server_now(),
    }
    res = await db.devices.insert_one(doc)
    await log_audit("device.create", current_user, "devices", str(res.inserted_id), {"name": payload.name})
    saved = await db.devices.find_one({"_id": res.inserted_id})
    data = serialize_doc(saved)
    data["raw_api_key"] = raw_key
    return data

@router.get("/{device_id}")
async def get_device(device_id: str, current_user: dict = Depends(require_permissions("devices.read"))):
    doc = await db.devices.find_one({"device_id": device_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Device not found")
    return serialize_doc(doc)

@router.put("/{device_id}")
async def update_device(device_id: str, payload: DeviceUpdate, current_user: dict = Depends(require_permissions("devices.write"))):
    patch = payload.model_dump(exclude_none=True)
    if "api_key" in patch:
        patch["api_key_hash"] = hash_device_key(patch.pop("api_key"), DEVICE_KEY_PEPPER)
    patch["updated_at"] = server_now()
    res = await db.devices.update_one({"device_id": device_id}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Device not found")
    await log_audit("device.update", current_user, "devices", device_id, patch)
    return serialize_doc(await db.devices.find_one({"device_id": device_id}))

@router.delete("/{device_id}")
async def delete_device(device_id: str, current_user: dict = Depends(require_permissions("devices.write"))):
    res = await db.devices.delete_one({"device_id": device_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Device not found")
    await log_audit("device.delete", current_user, "devices", device_id, {})
    return {"message": "deleted"}

@router.post("/{device_id}/authenticate")
async def authenticate(device_id: str, raw_key: str):
    device = await db.devices.find_one({"device_id": device_id})
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    if device.get("api_key_hash") != hash_device_key(raw_key, DEVICE_KEY_PEPPER):
        raise HTTPException(status_code=401, detail="Invalid device key")
    await db.devices.update_one({"device_id": device_id}, {"$set": {"status": "online", "last_seen": server_now(), "updated_at": server_now()}})
    return {"message": "authenticated"}
