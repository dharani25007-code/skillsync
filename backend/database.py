from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool
from dotenv import load_dotenv
import os
import socket

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_BASE_DIR, ".env"))

_raw_db_url = (os.getenv("DATABASE_URL") or "").strip()
if not _raw_db_url:
    DATABASE_URL = f"sqlite:///{os.path.join(_BASE_DIR, 'skillsync.db').replace(os.sep, '/')}"
elif _raw_db_url.startswith("postgres://"):
    DATABASE_URL = _raw_db_url.replace("postgres://", "postgresql://", 1)
else:
    DATABASE_URL = _raw_db_url

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
elif ":6543" in DATABASE_URL:
    # Supabase transaction pooler works best without client-side connection pooling
    engine = create_engine(
        DATABASE_URL,
        poolclass=NullPool,
        connect_args={"connect_timeout": 10},
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_size=3,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={"connect_timeout": 10},
    )

if not DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "do_connect")
    def _prefer_ipv4(_dialect, _conn_rec, _cargs, cparams):
        host = cparams.get("host")
        port = cparams.get("port") or 5432
        if host and "hostaddr" not in cparams:
            try:
                cparams["hostaddr"] = socket.getaddrinfo(host, int(port), socket.AF_INET)[0][4][0]
            except OSError:
                pass

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()