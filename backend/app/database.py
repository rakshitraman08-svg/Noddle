"""
Database setup for Noddle.
Uses SQLite for zero-config deployment. Swap SQLALCHEMY_DATABASE_URL
for a Postgres URL in production (e.g. on Render/Railway) with no other
code changes needed.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DB_PATH = os.environ.get("NODDLE_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "noddle.db"))
SQLALCHEMY_DATABASE_URL = os.environ.get("NODDLE_DATABASE_URL", f"sqlite:///{DB_PATH}")

connect_args = {"check_same_thread": False} if SQLALCHEMY_DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
