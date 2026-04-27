# Attendance Management Backend

## Run
```bash
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Swagger UI:
- http://127.0.0.1:8000/docs

## Bulk upload
Students:
```bash
python scripts/bulk_students.py --excel students.xlsx
```

Faculty:
```bash
python scripts/bulk_faculty.py --excel faculty.xlsx
```

Admins:
```bash
python scripts/bulk_admins.py --excel admins.xlsx
```

## Image storage
Local storage path:
`app/dataset/students/{roll}/{image_name}.jpg`

## Notes
- Server time is always used for timestamps.
- MongoDB initialization is idempotent.
- A default superadmin is recreated on startup if missing.
