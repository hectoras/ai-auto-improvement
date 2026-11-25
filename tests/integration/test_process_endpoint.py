from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ai_auto_improvement.application.controller.classify import (
    get_router as get_classify_router,
)
from ai_auto_improvement.application.controller.health import (
    get_router as get_health_router,
)
from ai_auto_improvement.application.service.classify_service import (
    ClassifyService,
)
from ai_auto_improvement.infrastructure.orm.prompt_repository import (
    PromptRepository,
)
from ai_auto_improvement.infrastructure.orm.sample_repository import (
    SampleRepository,
)
from tests.conftest import FakeOllamaClient, UnavailableOllamaClient


def make_test_app(service: ClassifyService) -> FastAPI:
    app = FastAPI()
    app.include_router(get_health_router())
    app.include_router(get_classify_router(lambda: service))
    return app


def make_service(session, *responses):
    return ClassifyService(
        core_model_name="test-model",
        ollama=FakeOllamaClient(*responses),
        prompt_repo=PromptRepository(session),
        sample_repo=SampleRepository(session),
        session=session,
    )


async def test_process_happy_path(seeded_session):
    async with AsyncClient(
        transport=ASGITransport(
            app=make_test_app(make_service(seeded_session, "technical_issue"))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/process", json={"user_message": "I cannot log in"}
        )
    assert response.status_code == 200
    assert response.json()["intent"] == "technical_issue"
    assert response.json()["prompt_id"] == 1


async def test_process_ollama_unavailable(seeded_session):
    service = ClassifyService(
        core_model_name="test-model",
        ollama=UnavailableOllamaClient(),
        prompt_repo=PromptRepository(seeded_session),
        sample_repo=SampleRepository(seeded_session),
        session=seeded_session,
    )
    async with AsyncClient(
        transport=ASGITransport(app=make_test_app(service)),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/process", json={"user_message": "I cannot log in"}
        )
    assert response.status_code == 503
    assert response.json()["detail"] == "LLM provider unavailable"


async def test_process_no_active_prompt(session):
    async with AsyncClient(
        transport=ASGITransport(
            app=make_test_app(make_service(session, "technical_issue"))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/process", json={"user_message": "I cannot log in"}
        )
    assert response.status_code == 503


async def test_process_invalid_input_type(seeded_session):
    async with AsyncClient(
        transport=ASGITransport(
            app=make_test_app(make_service(seeded_session))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post("/process", json={"user_message": 42})
    assert response.status_code == 422


async def test_process_missing_field(seeded_session):
    async with AsyncClient(
        transport=ASGITransport(
            app=make_test_app(make_service(seeded_session))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post("/process", json={})
    assert response.status_code == 422
