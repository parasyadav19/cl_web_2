import os
from urllib.parse import urlparse, urlunparse
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL nahi mila! Vercel Env me daal.")

# FIX 1: Driver saaf-saaf bata diya
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

# FIX 2: URL me ?supa=... / ?pgbouncer=... jaisa kuch hai to usko hata do
parsed = urlparse(DATABASE_URL)
clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))

# Vercel serverless ke liye pool chhota rakha hai
engine = create_engine(
    clean_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    pool_recycle=300,
    connect_args={"sslmode": "require"}
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ===== NEW - Auto Migration: purani table me naye column add karega, purana data nahi todega =====
# create_all() purani table ko alter nahi karta, isliye ye zaroori hai
def ensure_new_columns():
    try:
        with engine.begin() as conn:
            # students me face_descriptor
            conn.execute(text("ALTER TABLE students ADD COLUMN IF NOT EXISTS face_descriptor TEXT"))
            # attendance me naye column - hakunamatata wale
            conn.execute(text("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS time TIME"))
            conn.execute(text("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION"))
            conn.execute(text("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION"))
            conn.execute(text("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS distance_meters DOUBLE PRECISION"))
            # Already Marked Protection - agar pehle se nahi hai to banayega
            # Agar purane me duplicate (rollno, date) hai to ye fail hoga, par app nahi rukegi
            try:
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_student_date ON attendance(student_id, date)"))
            except Exception as e:
                print(f"Unique index skip: {e}")
        print("Migration OK - naye columns ready")
    except Exception as e:
        # Migration fail bhi ho to app rukegi nahi, bas print karega
        print(f"Migration skip: {e}")