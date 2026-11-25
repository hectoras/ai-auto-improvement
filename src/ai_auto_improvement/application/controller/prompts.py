from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends

from ...infrastructure.orm.prompt_repository import PromptRepository
from ..schemas import PromptRecord


def get_router(prompt_repo_dep: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/prompts", response_model=list[PromptRecord])
    async def list_prompts(
        repo: Annotated[PromptRepository, Depends(prompt_repo_dep)],
    ) -> list[PromptRecord]:
        active = await repo.get_active()
        active_id = active.id if active else None
        prompts = await repo.get_all()
        return [
            PromptRecord(
                id=p.id,
                prompt_text=p.prompt_text,
                change_reason=p.change_reason,
                created_at=p.created_at,
                is_active=(p.id == active_id),
            )
            for p in prompts
        ]

    return router
