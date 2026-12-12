import os, base64, re, math, json, io, datetime
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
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

# ===== HAKUNAMATATA CONFIG =====
COLLEGE_LAT = 23.272188
COLLEGE_LON = 77.447813
RADIUS_M = 100
CUTOFF_HOUR = 10
CUTOFF_MIN = 15

FACES_DIR = "/tmp/faces"
os.makedirs(FACES_DIR, exist_ok=True)

models.Base.metadata.create_all(bind=db.engine)
db.ensure_new_columns()  # <-- YE WALI LINE MAINE ADD KAR DI HAI

def clean_roll_no(roll_no: str):
    if not roll_no or not re.match(r"^[A-Za-z0-9_-]+$", str(roll_no)):
        raise HTTPException(400, "Galat Roll No format")
    return str(roll_no)

def check_password_strength(password: str):
    if not password:
        raise HTTPException(400, "Password dena zaroori hai")
    if len(password) < 6:
        raise HTTPException(400, "Password kam se kam 6 character ka rakho")
    return password

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dlambda/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def is_time_locked():
    now = datetime.datetime.now()
    cutoff = now.replace(hour=CUTOFF_HOUR, minute=CUTOFF_MIN, second=0, microsecond=0)
    return now > cutoff

def check_gps(lat, lon):
    if lat is None or lon is None:
        raise HTTPException(400, "GPS location nahi mili, Location ON kar")
    try:
        lat = float(lat); lon = float(lon)
    except:
        raise HTTPException(400, "Invalid Location")
    if lat == 0 and lon == 0:
        raise HTTPException(400, "Invalid Location - GPS Fake lag raha hai")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise HTTPException(400, "Invalid Location")
    return lat, lon

def is_holiday_today(session, today):
    h = session.query(models.Holiday).filter_by(date=today).first()
    return h.reason if h else None

def euclidean_distance(d1, d2):
    if not d1 or not d2 or len(d1) != len(d2):
        return 999
    return math.sqrt(sum((a-b)**2 for a, b in zip(d1, d2)))

@app.post("/auth/register")
def register(data: dict, session: Session = Depends(get_db)):
    roll_no = clean_roll_no(data.get("roll_no", ""))
    name = data.get("name")
    branch = data.get("branch")
    year = data.get("year")
    if not name or not branch or not year:
        raise HTTPException(400, "Name, Branch, Year sab dena zaroori hai")
    raw_pass = check_password_strength(data.get("password"))
    existing = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if existing:
        raise HTTPException(400, "Ye Roll No pehle se registered hai")
    face_image = data.get("face_image")
    if not face_image:
        raise HTTPException(400, "Pehle Face Capture kar bhai! 📷")
    try:
        b64 = face_image.split(",")[1] if "," in face_image else face_image
        img_bytes = base64.b64decode(b64, validate=True)
        if len(img_bytes) > 5 * 1024 * 1024:
            raise HTTPException(400, "Face photo bahut badi hai")
        face_path = f"{FACES_DIR}/{roll_no}.jpg"
        open(face_path, "wb").write(img_bytes)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Face image kharab hai, dobara capture kar")
    face_descriptor = data.get("face_descriptor")
    face_desc_str = None
    if face_descriptor:
        try:
            face_desc_str = json.dumps(face_descriptor) if isinstance(face_descriptor, list) else str(face_descriptor)
        except:
            face_desc_str = None
    s = models.Student(roll_no=roll_no, name=name, branch=branch, year=year, password_hash=pwd.hash(raw_pass), face_path=face_path, face_descriptor=face_desc_str)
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
    return {"access_token": "demo-token", "student": {"roll_no": s.roll_no, "name": s.name, "is_first_login": s.is_first_login}}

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
    return [{"id": r.id, "date": str(r.date), "status": r.status, "time": str(r.time) if r.time else None, "distance_meters": r.distance_meters} for r in rec]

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

@app.post("/attendance/check-distance")
def check_distance(data: dict):
    lat, lon = check_gps(data.get("latitude"), data.get("longitude"))
    dist = haversine(lat, lon, COLLEGE_LAT, COLLEGE_LON)
    return {"distance_meters": round(dist, 2), "inside": dist <= RADIUS_M, "radius": RADIUS_M, "locked": is_time_locked()}

@app.post("/attendance/face-scan")
def face_scan(data: dict, session: Session = Depends(get_db)):
    roll_no = clean_roll_no(data.get("roll_no", ""))
    s = session.query(models.Student).filter_by(roll_no=roll_no).first()
    if not s:
        raise HTTPException(404, "Student nahi mila")
    if is_time_locked():
        raise HTTPException(400, "Attendance Closed - 10:15 AM ke baad band hai")
    today = datetime.date.today()
    holiday_reason = is_holiday_today(session, today)
    if holiday_reason:
        raise HTTPException(400, f"Aaj Holiday hai - {holiday_reason}")
    already = session.query(models.Attendance).filter_by(student_id=s.id, date=today).first()
    if already:
        raise HTTPException(400, "Aaj ki attendance pehle se lagi hui hai")
    lat, lon = check_gps(data.get("latitude"), data.get("longitude"))
    dist = haversine(lat, lon, COLLEGE_LAT, COLLEGE_LON)
    if dist > RADIUS_M:
        raise HTTPException(400, f"College se bahar ho - {int(dist)}m door ho, 100m ke andar aao")
    live_desc = data.get("face_descriptor")
    if live_desc and s.face_descriptor:
        try:
            saved = json.loads(s.face_descriptor)
            d = euclidean_distance(saved, live_desc)
            if d > 0.6:
                raise HTTPException(400, "Face match nahi hua, dobara try kar")
        except HTTPException:
            raise
        except Exception:
            pass
    now_time = datetime.datetime.now().time()
    a = models.Attendance(student_id=s.id, date=today, time=now_time, status="Present", latitude=lat, longitude=lon, distance_meters=round(dist, 2))
    session.add(a)
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise HTTPException(400, "Aaj ki attendance pehle se lagi hui hai")
    return {"msg": "Attendance Marked!", "distance_meters": round(dist, 2), "time": str(now_time)}

@app.get("/attendance-summary")
def attendance_summary(session: Session = Depends(get_db)):
    today = datetime.date.today()
    total = session.query(models.Student).count()
    present = session.query(models.Attendance).filter_by(date=today).count()
    return {"date": str(today), "total": total, "present": present, "absent": total - present, "cutoff": "10:15 AM", "locked": is_time_locked()}

@app.get("/export-excel")
def export_excel(session: Session = Depends(get_db)):
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(500, "openpyxl install nahi hai - pip install openpyxl kar")
    today = datetime.date.today()
    rows = session.query(models.Attendance, models.Student).join(models.Student, models.Attendance.student_id == models.Student.id).filter(models.Attendance.date == today).order_by(models.Attendance.time).all()
    wb = Workbook()
    ws = wb.active
    ws.title = "Present"
    ws.append(["Roll No", "Name", "Branch", "Year", "Date", "Time", "Distance(m)"])
    for a, st in rows:
        ws.append([st.roll_no, st.name, st.branch, st.year, str(a.date), str(a.time), a.distance_meters])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=present-{today}.xlsx"})

@app.get("/export-absent-excel")
def export_absent_excel(session: Session = Depends(get_db)):
    try:
        from openpyxl import Workbook
    except ImportError:
        raise HTTPException(500, "openpyxl install nahi hai")
    today = datetime.date.today()
    present_ids = [r.student_id for r in session.query(models.Attendance).filter_by(date=today).all()]
    absent = session.query(models.Student).filter(~models.Student.id.in_(present_ids)).all() if present_ids else session.query(models.Student).all()
    wb = Workbook()
    ws = wb.active
    ws.title = "Absent"
    ws.append(["Roll No", "Name", "Branch", "Year", "Date"])
    for st in absent:
        ws.append([st.roll_no, st.name, st.branch, st.year, str(today)])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=absent-{today}.xlsx"})

@app.get("/debug-path")
def debug_path():
    return {"msg": "Backend chal raha hai"}

@app.get("/api/index/debug-path")
def debug_path2():
    return {"msg": "Backend chal raha hai - api/index se"}