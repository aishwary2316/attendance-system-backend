from io import BytesIO
import numpy as np
from PIL import Image
from app.config import FACE_MATCH_THRESHOLD, EMBEDDING_CACHE_TTL_SECONDS
from app.services.cache import embedding_cache
from app.db import db

try:
    import face_recognition as fr
    HAS_FACE_REC = True
except Exception:
    HAS_FACE_REC = False

def _fallback_embedding(image_bytes: bytes) -> list[float]:
    img = Image.open(BytesIO(image_bytes)).convert("L").resize((16, 8))
    arr = np.array(img, dtype=np.float32).flatten()
    if arr.std() == 0:
        arr = arr + 1.0
    arr = (arr - arr.mean()) / (arr.std() + 1e-8)
    return arr.tolist()

def extract_embedding(image_bytes: bytes) -> list[float] | None:
    if HAS_FACE_REC:
        try:
            img = fr.load_image_file(BytesIO(image_bytes))
            locs = fr.face_locations(img)
            if not locs:
                return None
            enc = fr.face_encodings(img, known_face_locations=[locs[0]])
            if enc:
                return enc[0].astype(float).tolist()
        except Exception:
            pass
    try:
        return _fallback_embedding(image_bytes)
    except Exception:
        return None

def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return -1.0
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    denom = (np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0:
        return -1.0
    return float(np.dot(va, vb) / denom)

async def refresh_embedding_cache(ttl: int = EMBEDDING_CACHE_TTL_SECONDS):
    docs = await db.users.find({"face_embeddings.0": {"$exists": True}, "is_active": {"$ne": False}}).to_list(length=5000)
    items = []
    for doc in docs:
        embeddings = doc.get("face_embeddings") or []
        for emb in embeddings:
            items.append({
                "user_id": str(doc["_id"]),
                "roll": doc.get("roll"),
                "name": doc.get("name"),
                "embedding": emb,
                "email": doc.get("email"),
                "primary_type": doc.get("primary_type"),
            })
    embedding_cache.set("all", items, ttl)
    return items

async def identify_student_from_image(image_bytes: bytes, threshold: float = FACE_MATCH_THRESHOLD):
    query_emb = extract_embedding(image_bytes)
    if query_emb is None:
        return None, 0.0

    cached = embedding_cache.get("all")
    if cached is None:
        cached = await refresh_embedding_cache()

    best = None
    best_score = -1.0
    for item in cached:
        score = cosine_similarity(query_emb, item["embedding"])
        if score > best_score:
            best_score = score
            best = item

    if best and best_score >= threshold:
        return best, best_score
    return None, best_score

async def enroll_face_embedding(user_id, image_bytes: bytes):
    emb = extract_embedding(image_bytes)
    if emb is None:
        return None
    from app.utils import oid, server_now
    user_oid = oid(user_id)
    if not user_oid:
        return None
    await db.users.update_one(
        {"_id": user_oid},
        {"$push": {"face_embeddings": emb}, "$set": {"updated_at": server_now()}}
    )
    embedding_cache.invalidate("all")
    return emb
