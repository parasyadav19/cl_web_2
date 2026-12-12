from sqlalchemy import Column, Integer, String, Date, Time, Float, Text, ForeignKey, Boolean, UniqueConstraint
from db import Base
import datetime

class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, autoincrement=True)
    roll_no = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=False)
    branch = Column(String(50))
    year = Column(String(20))
    password_hash = Column(String(255), nullable=False)
    is_first_login = Column(Boolean, default=True)
    face_path = Column(String(255), nullable=True)  # faces/21CS10045.jpg yaha save hoga
    # NEW - hakunamatata wale embeddings.pkl ki jagah, DB me hi save hoga
    # face-api.js se 128 numbers aayenge, JSON string me save karenge
    face_descriptor = Column(Text, nullable=True)

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    date = Column(Date, default=datetime.date.today)
    status = Column(String(20), default="Present")
    # NEW - hakunamatata wale geofencing ka data
    time = Column(Time, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    distance_meters = Column(Float, nullable=True)

    # NEW - Already Marked Protection: ek din me ek hi baar
    # Tere hakunamatata me UNIQUE(rollno, date) tha, yaha student_id se hai
    __table_args__ = (UniqueConstraint('student_id', 'date', name='uq_student_date'),)

class Form(Base):
    __tablename__ = "forms"
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    form_type = Column(String(50))
    status = Column(String(20), default="PENDING")

# NEW - hakunamatata wali holidays table
class Holiday(Base):
    __tablename__ = "holidays"
    date = Column(Date, primary_key=True)
    reason = Column(Text, nullable=False)