import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from ..config import settings

Base = declarative_base()

db_url = settings.database_url or os.getenv("DATABASE_URL", "")

# Configure PostgreSQL connection arguments (SSL for Supabase)
connect_args = {}
if "supabase" in db_url or "pooler" in db_url or "sslmode" in db_url:
    connect_args["sslmode"] = "require"

try:
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
        
    engine = create_engine(
        db_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        connect_args=connect_args
    )
except Exception:
    sqlite_path = settings.storage_dir / "app.db"
    engine = create_engine(f"sqlite:///{sqlite_path}", connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """
    Ensure the pgvector extension is enabled on PostgreSQL/Supabase and tables exist.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            conn.commit()
    except Exception:
        pass
        
    try:
        from .models import TemplateEmbedding
        Base.metadata.create_all(bind=engine)
    except Exception:
        pass


def get_db():
    """Dependency generator for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
