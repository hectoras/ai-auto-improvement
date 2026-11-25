from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_auto_improvement.application.service.improvement_service import (
    ImprovementService,
)
from ai_auto_improvement.infrastructure.orm.orm import PromptORM, ReviewORM
from ai_auto_improvement.infrastructure.orm.prompt_repository import (
    PromptRepository,
)
from ai_auto_improvement.infrastructure.orm.review_repository import (
    ReviewRepository,
)
from ai_auto_improvement.infrastructure.orm.sample_repository import (
    SampleRepository,
)
from tests.conftest import FakeOllamaClient

CLASSIFY_PROMPT = "Classify: {message}"
IMPROVE_PROMPT = (
    "Improve: {current_prompt} | passing: {passing_lines}"
    " | failing: {failing_lines}"
)


def make_service(session: AsyncSession, *responses: str) -> ImprovementService:
    return ImprovementService(
        evaluator_model_name="eval-model",
        ollama=FakeOllamaClient(*responses),
        prompt_repo=PromptRepository(session),
        sample_repo=SampleRepository(session),
        review_repo=ReviewRepository(session),
        session=session,
        classify_prompt=CLASSIFY_PROMPT,
        improve_prompt=IMPROVE_PROMPT,
    )


async def test_no_active_prompt_skips(session):
    await make_service(session).run_cycle()
    reviews = (await session.execute(select(ReviewORM))).scalars().all()
    assert reviews == []


async def test_no_unreviewed_samples_skips(seeded_session):
    await make_service(seeded_session).run_cycle()
    reviews = (await seeded_session.execute(select(ReviewORM))).scalars().all()
    assert reviews == []


async def test_all_correct_no_promotion(session_with_sample):
    # Evaluator agrees with computed_intent "academic_question"
    await make_service(session_with_sample, "academic_question").run_cycle()

    review = (
        await session_with_sample.execute(select(ReviewORM))
    ).scalar_one()
    assert review.promoted is False

    prompts = (
        (await session_with_sample.execute(select(PromptORM))).scalars().all()
    )
    assert len(prompts) == 1  # no new prompt created


async def test_misclassification_promotes_new_prompt(session_with_sample):
    # Evaluator says "technical_issue" but sample has "academic_question"
    improved = "DIAGNOSIS: wrong\nIMPROVED_PROMPT: Better prompt {message}"
    await make_service(
        session_with_sample, "technical_issue", improved
    ).run_cycle()

    review = (
        await session_with_sample.execute(select(ReviewORM))
    ).scalar_one()
    assert review.promoted is True

    prompts = (
        (await session_with_sample.execute(select(PromptORM))).scalars().all()
    )
    assert len(prompts) == 2
    assert prompts[1].prompt_text == "Better prompt {message}"


async def test_unparseable_evaluator_response_no_promotion(
    session_with_sample,
):
    # Evaluator finds a misclassification but returns a response without
    # IMPROVED_PROMPT: — the service falls back to promoted=False
    await make_service(
        session_with_sample,
        "technical_issue",
        "DIAGNOSIS: something went wrong",
    ).run_cycle()

    review = (
        await session_with_sample.execute(select(ReviewORM))
    ).scalar_one()
    assert review.promoted is False

    prompts = (
        (await session_with_sample.execute(select(PromptORM))).scalars().all()
    )
    assert len(prompts) == 1
