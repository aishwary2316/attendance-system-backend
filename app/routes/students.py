from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import GenericUserCreate, GenericUserUpdate
from app.auth import require_permissions
from app.services.user_service import create_user, list_users, get_user, update_user, delete_user, set_permission_overrides, grant_role_to_user, revoke_role_from_user

TYPE_NAME = "student"
READ_PERM = "students.read"
WRITE_PERM = "students.write"

router = APIRouter(prefix="/students", tags=["students"])

@router.get("")
@router.get("/")
async def list_items(skip: int = 0, limit: int = 100, current_user: dict = Depends(require_permissions(READ_PERM))):
    return await list_users(TYPE_NAME, skip=skip, limit=limit)

@router.post("")
@router.post("/")
async def create_item(payload: GenericUserCreate, current_user: dict = Depends(require_permissions(WRITE_PERM))):
    doc, err = await create_user(payload.model_dump(), TYPE_NAME, actor=current_user)
    if err == "email_exists":
        raise HTTPException(status_code=409, detail="Email already exists")
    if err == "roll_exists":
        raise HTTPException(status_code=409, detail="Roll already exists")
    if err == "idCode_exists":
        raise HTTPException(status_code=409, detail="idCode already exists")
    return doc

@router.get("/{user_id}")
async def get_item(user_id: str, current_user: dict = Depends(require_permissions(READ_PERM))):
    doc = await get_user(user_id)
    if not doc or doc.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    return doc

@router.put("/{user_id}")
async def update_item(user_id: str, payload: GenericUserUpdate, current_user: dict = Depends(require_permissions(WRITE_PERM))):
    existing = await get_user(user_id)
    if not existing or existing.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    patch = {k: v for k, v in payload.model_dump(exclude_none=True).items()}
    return await update_user(user_id, patch, actor=current_user)

@router.delete("/{user_id}")
async def delete_item(user_id: str, current_user: dict = Depends(require_permissions(WRITE_PERM))):
    existing = await get_user(user_id)
    if not existing or existing.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    ok = await delete_user(user_id, actor=current_user)
    if not ok:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "deleted"}

@router.patch("/{user_id}/permissions")
async def override_permissions(user_id: str, permissions: list[str], current_user: dict = Depends(require_permissions(WRITE_PERM))):
    existing = await get_user(user_id)
    if not existing or existing.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    return await set_permission_overrides(user_id, permissions, actor=current_user)

@router.post("/{user_id}/roles/{role_id}")
async def grant_role(user_id: str, role_id: str, current_user: dict = Depends(require_permissions(WRITE_PERM))):
    existing = await get_user(user_id)
    if not existing or existing.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    return await grant_role_to_user(user_id, role_id, actor=current_user)

@router.delete("/{user_id}/roles/{role_id}")
async def revoke_role(user_id: str, role_id: str, current_user: dict = Depends(require_permissions(WRITE_PERM))):
    existing = await get_user(user_id)
    if not existing or existing.get("primary_type") != TYPE_NAME:
        raise HTTPException(status_code=404, detail="User not found")
    await revoke_role_from_user(user_id, role_id, actor=current_user)
    return {"message": "revoked"}
