import os
from urllib.parse import urlparse, urlunparse
from sqlalchemy import create_engine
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
# psycopg ko ye samajh nahi aata, isliye invalid option bolta hai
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