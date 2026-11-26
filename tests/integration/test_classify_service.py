import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ai_auto_improvement.application.service.classify_service import (
    ClassifyService,
)
from ai_auto_improvement.infrastructure.ollama_client import OllamaError
from ai_auto_improvement.infrastructure.orm.prompt_repository import (
    PromptRepository,
)
from ai_auto_improvement.infrastructure.orm.sample_repository import (
    SampleRepository,
)
from tests.conftest import FakeOllamaClient, UnavailableOllamaClient


def make_service(session: AsyncSession, *responses: str) -> ClassifyService:
    return ClassifyService(
        core_model_name="test-model",
        ollama=FakeOllamaClient(*responses),
        prompt_repo=PromptRepository(session),
        sample_repo=SampleRepository(session),
        session=session,
    )


async def test_classify_returns_intent_and_prompt_id(seeded_session):
    intent, prompt_id = await make_service(
        seeded_session, "technical_issue"
    ).classify("I cannot log in")
    assert intent == "technical_issue"
    assert prompt_id == 1


async def test_classify_no_active_prompt_raises(session):
    with pytest.raises(RuntimeError, match="No active prompt"):
        await make_service(session, "technical_issue").classify("test")


async def test_classify_unknown_intent_defaults_to_general(seeded_session):
    intent, _ = await make_service(
        seeded_session, "i am very confident this is a junk response!"
    ).classify("some message")
    assert intent == "general"


async def test_classify_duplicate_message_does_not_crash(seeded_session):
    # The second call finds the sample already exists and skips the save,
    # but still returns the intent normally.
    service = make_service(
        seeded_session, "technical_issue", "technical_issue"
    )
    await service.classify("I cannot log in")
    intent, prompt_id = await service.classify("I cannot log in")
    assert intent == "technical_issue"
    assert prompt_id == 1


async def test_classify_ollama_error_propagates(seeded_session):
    service = ClassifyService(
        core_model_name="test-model",
        ollama=UnavailableOllamaClient(),
        prompt_repo=PromptRepository(seeded_session),
        sample_repo=SampleRepository(seeded_session),
        session=seeded_session,
    )
    with pytest.raises(OllamaError):
        await service.classify("test")
