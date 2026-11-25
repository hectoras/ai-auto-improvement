from datetime import UTC, datetime

import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import ai_auto_improvement.infrastructure.orm.orm  # noqa: F401
from ai_auto_improvement.domain.entities import Sample
from ai_auto_improvement.infrastructure.db.db import Base
from ai_auto_improvement.infrastructure.ollama_client import OllamaError
from ai_auto_improvement.infrastructure.orm.prompt_repository import (
    PromptRepository,
)
from ai_auto_improvement.infrastructure.orm.sample_repository import (
    SampleRepository,
)


class FakeOllamaClient:
    """Returns responses in order. Raises if an Exception is queued."""

    def __init__(self, *responses: str | Exception) -> None:
        self._responses = list(responses)

    async def generate(self, model: str, prompt: str) -> str:
        assert self._responses, "FakeOllamaClient ran out of responses"
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class UnavailableOllamaClient(FakeOllamaClient):
    """Always raises OllamaError."""

    def __init__(self) -> None:
        super().__init__(OllamaError("Ollama unreachable: connection refused"))


@pytest_asyncio.fixture
async def session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


@pytest_asyncio.fixture
async def seeded_session(session: AsyncSession) -> AsyncSession:
    """Session with one seeded and promoted prompt."""
    repo = PromptRepository(session)
    prompt = await repo.save(
        prompt_text=(
            "Classify this message into one of: technical_issue,"
            " academic_question, general. Reply with only the category."
            "\n\nMessage: {message}"
        ),
        change_reason="test seed",
    )
    await repo.promote(prompt)
    await session.commit()
    return session


@pytest_asyncio.fixture
async def session_with_sample(seeded_session: AsyncSession) -> AsyncSession:
    """Seeded session with one classified sample."""
    prompt_repo = PromptRepository(seeded_session)
    sample_repo = SampleRepository(seeded_session)
    prompt = await prompt_repo.get_active()
    await sample_repo.save(
        Sample(
            prompt_id=prompt.id,
            user_message="I cannot access my course materials",
            computed_intent="academic_question",
            created_at=datetime.now(UTC),
        )
    )
    await seeded_session.commit()
    return seeded_session
