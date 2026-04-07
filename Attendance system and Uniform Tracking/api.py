"""
api.py
------
FastAPI application for Smart Warehouse Monitoring System.
"""

import os
import shutil
import numpy as np
import cv2
from datetime import datetime, date
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import (
    init_db, get_db,
    Employee, AttendanceLog, HelmetLog, Violation
)
from schemas import (
    EmployeeCreate, EmployeeOut,
    AttendanceCreate, AttendanceOut,
    HelmetDetectionResponse, HelmetLogOut,
)
from helmet_service import run_helmet_detection

# ── Import util for face recognition ─────────────────────────────
import util

# ════════════════════════════════════════════════════════════════════
#  App setup
# ════════════════════════════════════════════════════════════════════
app = FastAPI(
    title="Smart Warehouse Monitoring API",
    description="Attendance tracking + PPE helmet compliance",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve Frontend (dashboard.html)
frontend_path = os.path.join(os.path.dirname(__file__), "frontend")
app.mount("/static", StaticFiles(directory=frontend_path), name="static")

UPLOAD_DIR  = "uploaded_videos"
OUTPUT_DIR  = "annotated_outputs"
MODEL_PATH  = "best.pt"

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


@app.on_event("startup")
def on_startup():
    init_db()


# ════════════════════════════════════════════════════════════════════
#  Health + Frontend
# ════════════════════════════════════════════════════════════════════
@app.get("/", tags=["Frontend"])
async def serve_dashboard():
    """يفتح صفحة الداشبورد الرئيسية"""
    return FileResponse(os.path.join(frontend_path, "dashboard.html"))


# ════════════════════════════════════════════════════════════════════
#  EMPLOYEES
# ════════════════════════════════════════════════════════════════════
@app.post("/employees", response_model=EmployeeOut, tags=["Employees"])
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    existing = db.query(Employee).filter(Employee.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Employee already registered")
    emp = Employee(name=payload.name, department=payload.department)
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return emp


@app.get("/employees", response_model=List[EmployeeOut], tags=["Employees"])
def list_employees(active_only: bool = True, db: Session = Depends(get_db)):
    q = db.query(Employee)
    if active_only:
        q = q.filter(Employee.is_active == True)
    return q.order_by(Employee.name).all()


# ════════════════════════════════════════════════════════════════════
#  ATTENDANCE
# ════════════════════════════════════════════════════════════════════
@app.post("/attendance/log", response_model=AttendanceOut, tags=["Attendance"])
def log_attendance(payload: AttendanceCreate, db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.name == payload.employee_name).first()
    record = AttendanceLog(
        employee_id   = emp.id if emp else None,
        employee_name = payload.employee_name,
        action        = payload.action,
        confidence    = payload.confidence,
        source        = payload.source,
        timestamp     = datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


# ─────────────────────────────────────────────────────────────
#  Face Recognition from Web Camera
# ─────────────────────────────────────────────────────────────
@app.post("/attendance/recognize", tags=["Attendance"])
async def recognize_face_from_web(
    file: UploadFile = File(...),
    action: str = Form("in"),
    db: Session = Depends(get_db)
):
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid image")

        name = util.recognize(frame, "./db")

        if name in ['unknown_person', 'no_persons_found']:
            return {
                "status": "unknown",
                "name": None,
                "message": "الشخص غير معروف. يرجى التسجيل أولاً."
            }

        attendance_payload = AttendanceCreate(
            employee_name = name,
            action        = action,
            source        = "web_camera"
        )

        log_attendance(attendance_payload, db)

        return {
            "status": "success",
            "name": name,
            "action": action,
            "message": f"تم تسجيل {name} بنجاح"
        }

    except Exception as e:
        print(f"Error in recognize: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


# باقي الـ endpoints (get attendance logs, today summary, detect/helmet ...)

@app.get("/attendance/logs", response_model=List[AttendanceOut], tags=["Attendance"])
def get_attendance_logs(...):   # نفس الكود القديم
    ... 

@app.get("/attendance/today", tags=["Attendance"])
def today_attendance_summary(db: Session = Depends(get_db)):
    ... # نفس الكود

# ─────────────────────────────────────────────────────────────
#  HELMET DETECTION
# ─────────────────────────────────────────────────────────────
@app.post("/detect/helmet", tags=["Helmet Detection"])
async def detect_helmet(
    video: UploadFile = File(...),
    conf_threshold: float = Form(0.4),
    sample_every: int = Form(1),
    db: Session = Depends(get_db),
):
    # باقي كود detect_helmet كما هو (انسخيه من الملف القديم)
    save_path = os.path.join(UPLOAD_DIR, video.filename)
    with open(save_path, "wb") as f:
        shutil.copyfileobj(video.file, f)

    try:
        result = run_helmet_detection(
            video_path = save_path,
            output_dir = OUTPUT_DIR,
            model_path = MODEL_PATH,
            conf_threshold = conf_threshold,
            sample_every_n_frames = sample_every,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference failed: {str(e)}")

    # ... (باقي كود حفظ HelmetLog و Violations) 
    # انسخي باقي الدالة كاملة من ملفك القديم

    # النهاية الصحيحة للدالة:
    db.commit()
    db.refresh(helmet_log)

    return {
        "log_id": helmet_log.id,
        "video_filename": result["video_filename"],
        "total_frames": result["total_frames"],
        "total_persons": result["total_persons"],
        "total_helmets": result["total_helmets"],
        "total_violations": result["total_violations"],
        "compliance_rate": result["compliance_rate"],
        "overall_status": result["overall_status"],
        "output_video_path": result["output_video_path"],
        "frame_results": result["frame_results"],
    }


# أضيفي باقي الدوال (get_helmet_logs, helmet_stats, list_violations) في النهاية