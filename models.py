from sqlalchemy import Column, Integer, String, Date, ForeignKey, Boolean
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

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    date = Column(Date, default=datetime.date.today)
    status = Column(String(20), default="Present")

class Form(Base):
    __tablename__ = "forms"
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    form_type = Column(String(50))
    status = Column(String(20), default="PENDING")