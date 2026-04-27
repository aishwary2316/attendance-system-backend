from pydantic import BaseModel
from typing import Optional, List, Dict, Any

class GoogleLoginRequest(BaseModel):
    id_token: str

class GenericUserCreate(BaseModel):
    name: str
    email: Optional[str] = None
    contact: Optional[str] = None
    roll: Optional[str] = None
    idCode: Optional[str] = None
    batch: Optional[str] = None
    department: Optional[str] = None
    branch: Optional[str] = None
    designation: Optional[str] = None
    is_active: bool = True
    permission_overrides: List[str] = []

class GenericUserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    contact: Optional[str] = None
    roll: Optional[str] = None
    idCode: Optional[str] = None
    batch: Optional[str] = None
    department: Optional[str] = None
    branch: Optional[str] = None
    designation: Optional[str] = None
    is_active: Optional[bool] = None
    permission_overrides: Optional[List[str]] = None

class PermissionCreate(BaseModel):
    name: str
    description: Optional[str] = None

class RoleCreate(BaseModel):
    name: str
    description: Optional[str] = None

class UserRoleCreate(BaseModel):
    user_id: str
    role_id: str
    scope: Dict[str, Any] = {}

class CourseCreate(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    faculty_id: Optional[str] = None

class GroupCreate(BaseModel):
    name: str
    course_id: str
    faculty_id: Optional[str] = None
    type: str = "static"
    filters: Dict[str, Any] = {}
    student_ids: List[str] = []

class SessionTemplateCreate(BaseModel):
    course_id: str
    faculty_id: str
    group_id: str
    recurrence: Dict[str, Any]
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class SessionCreate(BaseModel):
    template_id: Optional[str] = None
    course_id: str
    faculty_id: str
    group_id: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_minutes: Optional[int] = None
    status: Optional[str] = "scheduled"
    overrides: Dict[str, Any] = {}

class MarkAttendanceRequest(BaseModel):
    session_id: str
    student_id: str
    status: str = "present"
    method: str = "manual"
    confidence: Optional[float] = None
    device_id: Optional[str] = None

class DeviceCreate(BaseModel):
    name: str
    location: Optional[str] = None
    api_key: Optional[str] = None

class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    status: Optional[str] = None
    api_key: Optional[str] = None
