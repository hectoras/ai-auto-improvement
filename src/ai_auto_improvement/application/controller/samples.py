from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ...infrastructure.orm.sample_repository import SampleRepository
from ..schemas import SampleRecord


def get_router(sample_repo_dep: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/samples", response_model=list[SampleRecord])
    async def list_samples(
        repo: Annotated[SampleRepository, Depends(sample_repo_dep)],
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> list[SampleRecord]:
        samples = await repo.get_all(offset=offset, limit=limit)
        return [
            SampleRecord(
                id=s.id,
                prompt_id=s.prompt_id,
                user_message=s.user_message,
                computed_intent=s.computed_intent,
                created_at=s.created_at,
            )
            for s in samples
        ]

    return router
