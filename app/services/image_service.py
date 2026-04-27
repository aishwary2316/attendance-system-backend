from pathlib import Path
from fastapi import UploadFile
from fastapi.responses import FileResponse
from app.config import DATASET_ROOT
from app.utils import sanitize_filename, server_now
from app.db import db

def student_dir(roll: str) -> Path:
    p = Path(DATASET_ROOT) / str(roll)
    p.mkdir(parents=True, exist_ok=True)
    return p

async def save_student_image(roll: str, file: UploadFile, uploaded_by: str | None = None):
    folder = student_dir(roll)
    name = sanitize_filename(file.filename)
    target = folder / name
    if target.exists():
        stem, suffix = target.stem, target.suffix
        target = folder / f"{stem}_{int(server_now().timestamp())}{suffix}"
    content = await file.read()
    with open(target, "wb") as f:
        f.write(content)
    meta = {
        "roll": str(roll),
        "file_name": target.name,
        "path": str(target),
        "mime_type": file.content_type,
        "uploaded_at": server_now(),
        "uploaded_by": uploaded_by,
        "kind": "student_face",
    }
    await db.media_assets.update_one(
        {"roll": str(roll), "path": str(target)},
        {"$set": meta},
        upsert=True
    )
    return meta

async def list_student_images(roll: str):
    folder = student_dir(roll)
    if not folder.exists():
        return []
    return sorted([p.name for p in folder.iterdir() if p.is_file()])

def get_student_image_file(roll: str, file_name: str):
    path = student_dir(roll) / sanitize_filename(file_name)
    if not path.exists():
        return None
    return FileResponse(str(path))
