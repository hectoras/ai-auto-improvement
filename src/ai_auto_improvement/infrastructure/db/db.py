from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from ..config.config import Config

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


class Base(DeclarativeBase):
    pass


async def init_db(settings: Config) -> None:
    global _engine, _session_factory
    # orm import required so SQLAlchemy registers table metadata
    # before create_all
    import ai_auto_improvement.infrastructure.orm.orm  # noqa: F401

    _engine = create_async_engine(settings.database_url, echo=False)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@asynccontextmanager
async def session_context() -> AsyncGenerator[AsyncSession, None]:
    """For use outside FastAPI (lifespan, seeder)."""
    assert _session_factory is not None, (
        "DB not initialised — call init_db first"
    )
    async with _session_factory() as session:
        yield session


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI Depends — plain async generator."""
    assert _session_factory is not None, (
        "DB not initialised — call init_db first"
    )
    async with _session_factory() as session:
        yield session
