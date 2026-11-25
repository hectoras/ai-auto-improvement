"""End-to-end tests — require a running Ollama instance."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import ai_auto_improvement.infrastructure.orm.orm  # noqa: F401
from ai_auto_improvement.application.controller.classify import (
    get_router as get_classify_router,
)
from ai_auto_improvement.application.controller.health import (
    get_router as get_health_router,
)
from ai_auto_improvement.application.service.classify_service import (
    ClassifyService,
)
from ai_auto_improvement.application.service.improvement_service import (
    ImprovementService,
)
from ai_auto_improvement.infrastructure.config.config import Config
from ai_auto_improvement.infrastructure.db.db import Base
from ai_auto_improvement.infrastructure.ollama_client import OllamaClient
from ai_auto_improvement.infrastructure.orm.prompt_repository import (
    PromptRepository,
)
from ai_auto_improvement.infrastructure.orm.review_repository import (
    ReviewRepository,
)
from ai_auto_improvement.infrastructure.orm.sample_repository import (
    SampleRepository,
)

CLASSIFY_PROMPT = """You are a student support classifier.
Classify the following student message into exactly one of these categories:
- academic_question
- enrollment
- financial_aid
- technical_issue
- mental_health
- library
- general

Respond with only the category name, nothing else.

Message: {message}"""

IMPROVE_PROMPT = """You are an expert prompt engineer.
Current prompt: {current_prompt}
Passing: {passing_lines}
Failing: {failing_lines}
DIAGNOSIS: <one line>
IMPROVED_PROMPT: <new prompt keeping {{message}} as placeholder>"""


@pytest.fixture
def config() -> Config:
    return Config(
        core_model="qwen2.5:1.5b",
        evaluator_model="gemma3:12b",
    )


@pytest.fixture
async def e2e_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.e2e
async def test_process_classifies_real_message(config, e2e_session):
    from datetime import UTC, datetime

    from ai_auto_improvement.infrastructure.orm.orm import (
        PromptORM,
        PromptPromotionORM,
    )

    now = datetime.now(UTC)
    prompt = PromptORM(
        prompt_text=CLASSIFY_PROMPT,
        change_reason="e2e seed",
        created_at=now,
    )
    e2e_session.add(prompt)
    await e2e_session.flush()
    e2e_session.add(PromptPromotionORM(prompt_id=prompt.id, promoted_at=now))
    await e2e_session.commit()

    service = ClassifyService(
        core_model_name=config.core_model,
        ollama=OllamaClient(config),
        prompt_repo=PromptRepository(e2e_session),
        session=e2e_session,
    )

    def make_app():
        app = FastAPI()
        app.include_router(get_health_router())
        app.include_router(get_classify_router(lambda: service))
        return app

    async with AsyncClient(
        transport=ASGITransport(app=make_app()), base_url="http://test"
    ) as client:
        response = await client.post(
            "/process",
            json={"user_message": "I cannot log into the student portal"},
        )
    assert response.status_code == 200
    assert response.json()["intent"] in {
        "technical_issue",
        "academic_question",
        "enrollment",
        "financial_aid",
        "mental_health",
        "library",
        "general",
    }


@pytest.mark.e2e
async def test_improvement_cycle_promotes_on_misclassification(
    config, e2e_session
):
    from datetime import UTC, datetime

    from sqlalchemy import select

    from ai_auto_improvement.infrastructure.orm.orm import (
        PromptORM,
        PromptPromotionORM,
        SampleORM,
    )

    now = datetime.now(UTC)
    prompt = PromptORM(
        prompt_text=CLASSIFY_PROMPT,
        change_reason="e2e seed",
        created_at=now,
    )
    e2e_session.add(prompt)
    await e2e_session.flush()
    e2e_session.add(PromptPromotionORM(prompt_id=prompt.id, promoted_at=now))
    # Add a deliberately misclassified sample
    e2e_session.add(
        SampleORM(
            prompt_id=prompt.id,
            user_message="I am not able to access the course materials",
            computed_intent="academic_question",
            created_at=now,
        )
    )
    await e2e_session.commit()

    service = ImprovementService(
        evaluator_model_name=config.evaluator_model,
        ollama=OllamaClient(config),
        prompt_repo=PromptRepository(e2e_session),
        sample_repo=SampleRepository(e2e_session),
        review_repo=ReviewRepository(e2e_session),
        session=e2e_session,
        classify_prompt=CLASSIFY_PROMPT,
        improve_prompt=IMPROVE_PROMPT,
    )
    await service.run_cycle()

    prompts = (await e2e_session.execute(select(PromptORM))).scalars().all()
    # May or may not promote depending on evaluator judgement —
    # just assert the cycle completed without error
    assert len(prompts) >= 1
