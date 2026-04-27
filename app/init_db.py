import os
from app.db import db
from app.config import SUPERADMIN_EMAIL, SUPERADMIN_NAME, DATASET_ROOT, LOG_DIR
from app.utils import server_now, oid

DEFAULT_PERMISSIONS = [
    ("system.manage", "Full system access"),
    ("users.read", "Read users"), ("users.write", "Create/update/delete users"),
    ("students.read", "Read students"), ("students.write", "Create/update/delete students"),
    ("faculty.read", "Read faculty"), ("faculty.write", "Create/update/delete faculty"),
    ("admins.read", "Read admins"), ("admins.write", "Create/update/delete admins"),
    ("roles.read", "Read roles"), ("roles.write", "Create/update/delete roles"),
    ("permissions.read", "Read permissions"), ("permissions.write", "Create/update/delete permissions"),
    ("user_roles.read", "Read user-role assignments"), ("user_roles.write", "Create/update/delete user-role assignments"),
    ("courses.read", "Read courses"), ("courses.write", "Create/update/delete courses"),
    ("groups.read", "Read groups"), ("groups.write", "Create/update/delete groups"),
    ("session_templates.read", "Read session templates"), ("session_templates.write", "Create/update/delete session templates"),
    ("sessions.read", "Read sessions"), ("sessions.write", "Create/update/delete sessions"),
    ("attendance.read", "Read attendance"), ("attendance.write", "Create/update/delete attendance"),
    ("devices.read", "Read devices"), ("devices.write", "Create/update/delete devices"),
    ("images.read", "Read images"), ("images.write", "Upload/delete images"),
    ("audit.read", "Read audit logs"), ("reports.read", "Read reports"),
]

DEFAULT_ROLES = [
    ("superadmin", "Super administrator", ["system.manage", "*"]),
    ("admin", "Administrative user", [
        "users.read","users.write","students.read","students.write","faculty.read","faculty.write",
        "admins.read","admins.write","roles.read","roles.write","permissions.read","permissions.write",
        "user_roles.read","user_roles.write","courses.read","courses.write","groups.read","groups.write",
        "session_templates.read","session_templates.write","sessions.read","sessions.write",
        "attendance.read","attendance.write","devices.read","devices.write","images.read","images.write",
        "audit.read","reports.read"
    ]),
    ("faculty", "Faculty member", [
        "students.read","courses.read","groups.read","session_templates.read","session_templates.write",
        "sessions.read","sessions.write","attendance.read","attendance.write","images.read","reports.read"
    ]),
    ("student", "Student", ["attendance.read","images.read","reports.read"]),
]

async def ensure_collections_and_indexes():
    os.makedirs(DATASET_ROOT, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    await db.users.create_index("email", unique=True, sparse=True)
    await db.users.create_index("roll", unique=True, sparse=True)
    await db.users.create_index("idCode", unique=True, sparse=True)
    await db.roles.create_index("name", unique=True)
    await db.permissions.create_index("name", unique=True)
    await db.user_roles.create_index([("user_id", 1), ("role_id", 1), ("active", 1)])
    await db.courses.create_index("code", unique=True)
    await db.groups.create_index([("course_id", 1), ("faculty_id", 1)])
    await db.session_templates.create_index([("course_id", 1), ("faculty_id", 1), ("group_id", 1)])
    await db.sessions.create_index([("faculty_id", 1), ("start_time", 1)])
    await db.sessions.create_index([("group_id", 1), ("status", 1)])
    await db.session_attendance.create_index([("session_id", 1), ("student_id", 1)], unique=True)
    await db.session_attendance.create_index([("student_id", 1)])
    await db.devices.create_index("name", unique=True, sparse=True)
    await db.devices.create_index("device_id", unique=True, sparse=True)
    await db.media_assets.create_index([("roll", 1), ("path", 1)], unique=True)
    await db.audit_logs.create_index([("timestamp", 1)])

async def ensure_permissions_and_roles():
    perm_ids = {}
    for name, desc in DEFAULT_PERMISSIONS:
        doc = await db.permissions.find_one({"name": name})
        if not doc:
            res = await db.permissions.insert_one({"name": name, "description": desc, "created_at": server_now(), "updated_at": server_now()})
            perm_ids[name] = res.inserted_id
        else:
            perm_ids[name] = doc["_id"]

    for role_name, desc, perm_names in DEFAULT_ROLES:
        perm_object_ids = [perm_ids[p] for p in perm_names if p in perm_ids]
        doc = await db.roles.find_one({"name": role_name})
        if not doc:
            await db.roles.insert_one({
                "name": role_name,
                "description": desc,
                "permission_ids": perm_object_ids,
                "is_system": True,
                "created_at": server_now(),
                "updated_at": server_now(),
            })
        else:
            await db.roles.update_one({"_id": doc["_id"]}, {"$set": {"permission_ids": perm_object_ids, "description": desc, "updated_at": server_now()}})

async def ensure_superadmin():
    superadmin = await db.users.find_one({"email": SUPERADMIN_EMAIL})
    role = await db.roles.find_one({"name": "superadmin"})
    if not superadmin:
        res = await db.users.insert_one({
            "name": SUPERADMIN_NAME,
            "email": SUPERADMIN_EMAIL,
            "primary_type": "superadmin",
            "is_superadmin": True,
            "is_active": True,
            "permission_overrides": ["system.manage", "*"],
            "created_at": server_now(),
            "updated_at": server_now(),
        })
        superadmin = await db.users.find_one({"_id": res.inserted_id})
    if role and superadmin:
        existing = await db.user_roles.find_one({"user_id": superadmin["_id"], "role_id": role["_id"], "active": True})
        if not existing:
            await db.user_roles.insert_one({
                "user_id": superadmin["_id"],
                "role_id": role["_id"],
                "scope": {"global": True},
                "start_date": server_now(),
                "end_date": None,
                "active": True,
                "created_at": server_now(),
            })
    return superadmin

async def init_db():
    await ensure_collections_and_indexes()
    await ensure_permissions_and_roles()
    await ensure_superadmin()
