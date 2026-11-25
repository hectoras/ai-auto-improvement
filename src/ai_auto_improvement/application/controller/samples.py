from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ...infrastructure.orm.review_repository import ReviewRepository
from ...infrastructure.orm.sample_repository import SampleRepository
from ..schemas import ReviewSampleRecord, SampleListItem, SampleRecord


def get_router(
    sample_repo_dep: Callable, review_repo_dep: Callable
) -> APIRouter:
    router = APIRouter()

    @router.get("/samples", response_model=list[SampleListItem])
    async def list_samples(
        sample_repo: Annotated[SampleRepository, Depends(sample_repo_dep)],
        review_repo: Annotated[ReviewRepository, Depends(review_repo_dep)],
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> list[SampleListItem]:
        samples = await sample_repo.get_all(offset=offset, limit=limit)
        review_map = await review_repo.get_for_samples(samples)
        return [
            SampleListItem(
                sample=SampleRecord(
                    id=s.id,
                    prompt_id=s.prompt_id,
                    user_message=s.user_message,
                    computed_intent=s.computed_intent,
                    created_at=s.created_at,
                ),
                review_sample=(
                    ReviewSampleRecord(
                        evaluator_intent=rs.evaluator_intent,
                        is_correct=rs.is_correct,
                    )
                    if (rs := review_map.get(s.id))
                    else None
                ),
            )
            for s in samples
        ]

    return router
