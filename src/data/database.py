"""
Database connection management and session handling.

Provides both sync and async database sessions for SQLAlchemy.
"""

from contextlib import asynccontextmanager, contextmanager
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import Pool

from src.config import settings

# ============================================================================
# Base Model
# ============================================================================
Base = declarative_base()

# ============================================================================
# Synchronous Database Engine
# ============================================================================
engine = create_engine(
    settings.postgres_uri,
    pool_size=settings.postgres_pool_size,
    max_overflow=settings.postgres_max_overflow,
    pool_pre_ping=True,  # Verify connections before using
    echo=settings.enable_sql_echo,  # Log SQL statements if enabled
)

# Synchronous session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# ============================================================================
# Asynchronous Database Engine
# ============================================================================
async_engine = create_async_engine(
    settings.async_postgres_uri,
    pool_size=settings.postgres_pool_size,
    max_overflow=settings.postgres_max_overflow,
    pool_pre_ping=True,
    echo=settings.enable_sql_echo,
)

# Asynchronous session factory
AsyncSessionLocal = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# ============================================================================
# Connection Pool Events
# ============================================================================
@event.listens_for(Pool, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """Set SQLite pragmas (if using SQLite for testing)."""
    # This is only for SQLite - PostgreSQL doesn't need this
    pass


@event.listens_for(Pool, "checkout")
def receive_checkout(dbapi_conn, connection_record, connection_proxy):
    """Log connection checkouts in debug mode."""
    if settings.debug:
        print(f"Connection checked out from pool: {id(dbapi_conn)}")


# ============================================================================
# Database Initialization
# ============================================================================
def init_db() -> None:
    """
    Initialize database schema.

    Creates all tables defined in models.
    Only use in development - use Alembic migrations in production.
    """
    Base.metadata.create_all(bind=engine)


async def init_async_db() -> None:
    """
    Initialize database schema (async version).

    Creates all tables defined in models.
    Only use in development - use Alembic migrations in production.
    """
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def drop_db() -> None:
    """
    Drop all database tables.

    WARNING: This will delete all data!
    Only use in development/testing.
    """
    Base.metadata.drop_all(bind=engine)


async def drop_async_db() -> None:
    """
    Drop all database tables (async version).

    WARNING: This will delete all data!
    Only use in development/testing.
    """
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ============================================================================
# Synchronous Session Context Manager
# ============================================================================
@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Get database session (synchronous).

    Usage:
        with get_db() as db:
            result = db.query(Investigation).all()

    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================================
# Asynchronous Session Context Manager
# ============================================================================
@asynccontextmanager
async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Get database session (asynchronous).

    Usage:
        async with get_async_db() as db:
            result = await db.execute(select(Investigation))

    Yields:
        Async database session
    """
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
# FastAPI Dependency (Synchronous)
# ============================================================================
def get_db_session() -> Generator[Session, None, None]:
    """
    FastAPI dependency for database sessions.

    Usage in FastAPI:
        @app.get("/investigations")
        def list_investigations(db: Session = Depends(get_db_session)):
            return db.query(Investigation).all()

    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================================================================
# FastAPI Dependency (Asynchronous)
# ============================================================================
async def get_async_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency for async database sessions.

    Usage in FastAPI:
        @app.get("/investigations")
        async def list_investigations(db: AsyncSession = Depends(get_async_db_session)):
            result = await db.execute(select(Investigation))
            return result.scalars().all()

    Yields:
        Async database session
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# ============================================================================
# Health Check
# ============================================================================
def check_db_health() -> bool:
    """
    Check database connectivity.

    Returns:
        True if database is accessible, False otherwise
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def check_async_db_health() -> bool:
    """
    Check database connectivity (async version).

    Returns:
        True if database is accessible, False otherwise
    """
    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
