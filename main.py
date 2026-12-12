import os, base64, re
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

# FIX: Vercel pe faces/ read-only hai, isliye /tmp/faces use karenge
# Local pe bhi /tmp chal jayega, Vercel pe bhi
FACES_DIR = "/tmp/faces"
os.makedirs(FACES_DIR, exist_ok=True)

models.Base.metadata.create_all(bind=db.engine)

def clean_roll_no(roll_no: str):
    # Sirf A-Z, 0-9, _ , - allowed hai, ../ jaisa hack block
    if not roll_no or not re.match(r"^[A-Za-z0-9_-]+$", str(roll_no)):
        raise HTTPException(400, "Galat Roll No format")
    return str(roll_no)

def check_password_strength(password: str):
    if not password:
        raise HTTPException(400, "Password dena zaroori hai")
    if len(password) < 6:
        raise HTTPException(400, "Password kam se kam 6 character ka rakho")
    return password

@app.post("/auth/register")
def register(data: dict, session: Session = Depends(get_db)):
    roll_no = clean_roll_no(data.get("roll_no", ""))
    name = data.get("name")
    branch = data.get("branch")
    year = data.get("year")

    if not name or not branch or not year:
        raise HTTPException(400, "Name, Branch, Year sab dena zaroori hai")

    # Default password HATA DIYA - ab password compulsory hai
    raw_pass = check_password_strength(data.get("password"))

    existing = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if existing:
        raise HTTPException(400, "Ye Roll No pehle se registered hai")

    # ===== FACE SAVE =====
    face_image = data.get("face_image")
    if not face_image:
        raise HTTPException(400, "Pehle Face Capture kar bhai! 📷")
    try:
        b64 = face_image.split(",")[1] if "," in face_image else face_image
        img_bytes = base64.b64decode(b64, validate=True)
        if len(img_bytes) > 5 * 1024 * 1024:  # 5MB se badi photo nahi
            raise HTTPException(400, "Face photo bahut badi hai")
        face_path = f"{FACES_DIR}/{roll_no}.jpg"
        open(face_path, "wb").write(img_bytes)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Face image kharab hai, dobara capture kar")

    s = models.Student(
        roll_no=roll_no,
        name=name,
        branch=branch,
        year=year,
        password_hash=pwd.hash(raw_pass),
        face_path=face_path
    )
    session.add(s)
    session.commit()
    return {"msg": "Registered with Face!"}

@app.post("/auth/login")
def login(data: dict, session: Session = Depends(get_db)):
    roll_no = data.get("roll_no")
    password = data.get("password")
    if not roll_no or not password:
        raise HTTPException(401, "Galat Roll No / Password")
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s or not pwd.verify(password, s.password_hash):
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
    roll_no = data.get("roll_no")
    if not roll_no:
        raise HTTPException(400, "Roll No dena zaroori hai")
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    if not data.get("old_password") or not pwd.verify(data["old_password"], s.password_hash):
        raise HTTPException(401, "Old Password Galat")
    # Naya password bhi strong hona chahiye
    new_pass = check_password_strength(data.get("new_password"))
    s.password_hash = pwd.hash(new_pass)
    s.is_first_login = False
    session.commit()
    return {"msg": "Password Changed"}

@app.get("/attendance")
def get_attendance(roll_no: str, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=clean_roll_no(roll_no)).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    rec = session.query(models.Attendance).filter_by(student_id=s.id).all()
    return [{"id": r.id, "date": str(r.date), "status": r.status} for r in rec]

@app.get("/forms")
def get_forms(roll_no: str, session: Session = Depends(get_db)):
    s = session.query(models.Student).filter_by(roll_no=clean_roll_no(roll_no)).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    rec = session.query(models.Form).filter_by(student_id=s.id).all()
    return [{"id": r.id, "form_type": r.form_type, "status": r.status} for r in rec]

@app.post("/forms")
def apply_form(data: dict, session: Session = Depends(get_db)):
    roll_no = clean_roll_no(data.get("roll_no", ""))
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    if not data.get("form_type"):
        raise HTTPException(400, "Form type dena zaroori hai")
    f = models.Form(student_id=s.id, form_type=data["form_type"])
    session.add(f)
    session.commit()
    return {"msg": "Form Applied"}

@app.post("/attendance/face-scan")
def face_scan(data: dict):
    return {"msg": "Face Scan - Baad me add hoga"}



@app.get("/debug-path")
def debug_path():
    return {"msg": "Backend chal raha hai"}

@app.get("/api/index/debug-path")
def debug_path2():
    return {"msg": "Backend chal raha hai - api/index se"}