import asyncio
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.config import ALLOWED_CORS_ORIGINS
from app.logging_setup import logger
from app.init_db import init_db, ensure_superadmin
from app.routes import auth, users, students, faculty, admins, permissions, roles, user_roles, courses, groups, session_templates, sessions, attendance, devices, images, health
from app.db import db
from app.utils import server_now

app = FastAPI(title="Attendance Management Backend", version="1.0.0")

origins = ["*"] if ALLOWED_CORS_ORIGINS == ["*"] else ALLOWED_CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(f"{request.method} {request.url.path} {response.status_code} {duration_ms}ms")
    try:
        await db.audit_logs.insert_one({
            "action": "http.request",
            "method": request.method,
            "path": str(request.url.path),
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "timestamp": server_now(),
        })
    except Exception:
        pass
    return response

async def watchdog():
    while True:
        try:
            await ensure_superadmin()
        except Exception as e:
            logger.exception(f"superadmin watchdog failed: {e}")
        await asyncio.sleep(1800)

@app.on_event("startup")
async def startup():
    await init_db()
    asyncio.create_task(watchdog())

app.include_router(auth.router)
app.include_router(health.router)
app.include_router(users.router)
app.include_router(students.router)
app.include_router(faculty.router)
app.include_router(admins.router)
app.include_router(permissions.router)
app.include_router(roles.router)
app.include_router(user_roles.router)
app.include_router(courses.router)
app.include_router(groups.router)
app.include_router(session_templates.router)
app.include_router(sessions.router)
app.include_router(attendance.router)
app.include_router(devices.router)
app.include_router(images.router)
