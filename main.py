import os, base64
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from passlib.context import CryptContext
import models, db
from db import get_db

app = FastAPI()
pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# Naya folder - sabki face photo yahi save hogi
os.makedirs("faces", exist_ok=True)

models.Base.metadata.create_all(bind=db.engine)

@app.post("/auth/register")
def register(data: dict, session: Session = Depends(get_db)):
    existing = session.query(models.Student).filter_by(roll_no=data["roll_no"]).first()
    if existing:
        raise HTTPException(400, "Ye Roll No pehle se registered hai")

    # ===== FACE SAVE =====
    face_image = data.get("face_image")
    if not face_image:
        raise HTTPException(400, "Pehle Face Capture kar bhai! 📷")
    try:
        b64 = face_image.split(",")[1] if "," in face_image else face_image
        img_bytes = base64.b64decode(b64)
        face_path = f"faces/{data['roll_no']}.jpg"
        open(face_path, "wb").write(img_bytes)
    except:
        raise HTTPException(400, "Face image kharab hai, dobara capture kar")

    raw_pass = data.get("password") or f"{data['roll_no']}@123"
    s = models.Student(
        roll_no=data["roll_no"],
        name=data["name"],
        branch=data["branch"],
        year=data["year"],
        password_hash=pwd.hash(raw_pass),
        face_path=face_path
    )
    session.add(s)
    session.commit()
    return {"msg": "Registered with Face!"}

@app.post("/auth/login")
def login(data: dict, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=data["roll_no"]).first()
    if not s or not pwd.verify(data["password"], s.password_hash):
        raise HTTPException(401, "Galat Roll No / Password")
    return {
        "access_token": "demo-token",
        "student": {
            "roll_no": s.roll_no,
            "name": s.name,
            "is_first_login": s.is_first_login
        }
    }

@app.post("/auth/change-password")
def change_password(data: dict, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=data["roll_no"]).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    if not pwd.verify(data["old_password"], s.password_hash):
        raise HTTPException(401, "Old Password Galat")
    s.password_hash = pwd.hash(data["new_password"])
    s.is_first_login = False
    session.commit()
    return {"msg": "Password Changed"}

@app.get("/attendance")
def get_attendance(roll_no: str, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    rec = session.query(models.Attendance).filter_by(student_id=s.id).all()
    return [{"id": r.id, "date": str(r.date), "status": r.status} for r in rec]

@app.get("/forms")
def get_forms(roll_no: str, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    rec = session.query(models.Form).filter_by(student_id=s.id).all()
    return [{"id": r.id, "form_type": r.form_type, "status": r.status} for r in rec]

@app.post("/forms")
def apply_form(data: dict, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=data["roll_no"]).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    f = models.Form(student_id=s.id, form_type=data["form_type"])
    session.add(f)
    session.commit()
    return {"msg": "Form Applied"}

@app.post("/attendance/face-scan")
def face_scan(data: dict):
    return {"msg": "Face Scan - Baad me add hoga"}