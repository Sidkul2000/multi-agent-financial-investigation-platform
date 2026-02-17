"""
Database connection management.

Supports both SQLite (default, no Docker) and PostgreSQL (production).
Configured via DATABASE_URL in .env:
  - SQLite:     sqlite:///./data/investigations.db
  - PostgreSQL: postgresql://user:pass@localhost:5434/investigations
"""

import logging
from contextlib import asynccontextmanager, contextmanager
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)

# ============================================================================
# Load Settings
# ============================================================================
from src.config import settings

DATABASE_URL = settings.database_url
IS_SQLITE = DATABASE_URL.startswith("sqlite")

logger.info(f"[DB] Using database: {'SQLite' if IS_SQLITE else 'PostgreSQL'}")
logger.info(f"[DB] URL: {DATABASE_URL}")

# ============================================================================
# Base Model
# ============================================================================
Base = declarative_base()

# ============================================================================
# Engine Configuration
# ============================================================================
if IS_SQLITE:
    # SQLite: single thread check disabled so FastAPI background tasks work
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=settings.enable_sql_echo,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragmas(dbapi_conn, connection_record):
        """Enable WAL mode for better concurrency in SQLite."""
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

else:
    # PostgreSQL
    engine = create_engine(
        DATABASE_URL,
        pool_size=settings.postgres_pool_size,
        max_overflow=settings.postgres_max_overflow,
        pool_pre_ping=True,
        echo=settings.enable_sql_echo,
    )

# Synchronous session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# ============================================================================
# Async Engine (SQLite uses aiosqlite, PostgreSQL uses asyncpg)
# ============================================================================
try:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    if IS_SQLITE:
        async_db_url = DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")
    else:
        async_db_url = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

    async_engine = create_async_engine(async_db_url, echo=settings.enable_sql_echo)
    AsyncSessionLocal = async_sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    ASYNC_AVAILABLE = True
except Exception as e:
    logger.warning(f"[DB] Async database not available: {e}")
    ASYNC_AVAILABLE = False
    async_engine = None
    AsyncSessionLocal = None


# ============================================================================
# Database Initialization
# ============================================================================
def init_db() -> None:
    """Create all tables. Safe to call multiple times."""
    Base.metadata.create_all(bind=engine)
    logger.info("[DB] Tables created/verified")


async def init_async_db() -> None:
    """Create all tables (async version)."""
    if not ASYNC_AVAILABLE or async_engine is None:
        return
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ============================================================================
# Session Context Managers
# ============================================================================
@contextmanager
def get_db() -> Generator[Session, None, None]:
    """Synchronous database session context manager."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@asynccontextmanager
async def get_async_db() -> AsyncGenerator:
    """Async database session context manager."""
    if not ASYNC_AVAILABLE or AsyncSessionLocal is None:
        raise RuntimeError("Async database not available")
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ============================================================================
# FastAPI Dependencies
# ============================================================================
def get_db_session() -> Generator[Session, None, None]:
    """FastAPI dependency for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_async_db_session() -> AsyncGenerator:
    """FastAPI dependency for async database sessions."""
    if not ASYNC_AVAILABLE or AsyncSessionLocal is None:
        raise RuntimeError("Async database not available")
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# ============================================================================
# Health Check
# ============================================================================
def check_db_health() -> bool:
    """Check database connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
