from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.auth import require_permissions
from app.db import db
from app.utils import server_now
from app.services.image_service import save_student_image, list_student_images, get_student_image_file
from app.services.face_recognition import enroll_face_embedding
from app.services.audit import log_audit

router = APIRouter(prefix="/images", tags=["images"])

@router.post("/students/{roll}/upload")
async def upload_student_image(roll: str, file: UploadFile = File(...), current_user: dict = Depends(require_permissions("images.write"))):
    meta = await save_student_image(roll, file, uploaded_by=str(current_user.get("_id")))
    await log_audit("image.upload", current_user, "media_assets", roll, meta)
    return meta

@router.get("/students/{roll}")
async def list_images(roll: str, current_user: dict = Depends(require_permissions("images.read"))):
    return {"roll": roll, "images": await list_student_images(roll)}

@router.get("/students/{roll}/{file_name}")
async def fetch_image(roll: str, file_name: str, current_user: dict = Depends(require_permissions("images.read"))):
    resp = get_student_image_file(roll, file_name)
    if resp is None:
        raise HTTPException(status_code=404, detail="Image not found")
    return resp

@router.delete("/students/{roll}/{file_name}")
async def delete_image(roll: str, file_name: str, current_user: dict = Depends(require_permissions("images.write"))):
    from pathlib import Path
    from app.config import DATASET_ROOT
    path = Path(DATASET_ROOT) / str(roll) / file_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    path.unlink()
    await db.media_assets.delete_many({"roll": str(roll), "file_name": file_name})
    await log_audit("image.delete", current_user, "media_assets", roll, {"file_name": file_name})
    return {"message": "deleted"}

@router.post("/students/{student_id}/enroll-face")
async def enroll_face(student_id: str, file: UploadFile = File(...), current_user: dict = Depends(require_permissions("images.write"))):
    image_bytes = await file.read()
    meta = await save_student_image(student_id, file, uploaded_by=str(current_user.get("_id")))
    emb = await enroll_face_embedding(student_id, image_bytes)
    if emb is None:
        raise HTTPException(status_code=400, detail="Face could not be detected or embedding generation failed")
    await log_audit("face.enroll", current_user, "users", student_id, {"image": meta["path"]})
    return {"message": "enrolled", "image": meta, "embedding_length": len(emb)}
