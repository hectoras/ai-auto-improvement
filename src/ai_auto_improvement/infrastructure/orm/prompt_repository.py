from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.entities import Prompt
from .orm import PromptORM, PromptPromotionORM


class PromptRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(orm: PromptORM) -> Prompt:
        return Prompt(
            id=orm.id,
            prompt_text=orm.prompt_text,
            change_reason=orm.change_reason,
            created_at=orm.created_at,
        )

    async def get_active(self) -> Prompt | None:
        result = await self._session.execute(
            select(PromptORM)
            .join(
                PromptPromotionORM,
                PromptPromotionORM.prompt_id == PromptORM.id,
            )
            .order_by(PromptPromotionORM.promoted_at.desc())
            .limit(1)
        )
        orm = result.scalar_one_or_none()
        return self._to_entity(orm) if orm else None

    async def get_by_ids(self, ids: list[int]) -> dict[int, Prompt]:
        result = await self._session.execute(
            select(PromptORM).where(PromptORM.id.in_(ids))
        )
        return {orm.id: self._to_entity(orm) for orm in result.scalars().all()}

    async def get_all(self) -> list[Prompt]:
        result = await self._session.execute(
            select(PromptORM).order_by(PromptORM.id.asc())
        )
        return [self._to_entity(orm) for orm in result.scalars().all()]

    async def save(self, prompt_text: str, change_reason: str) -> Prompt:
        orm = PromptORM(
            prompt_text=prompt_text,
            change_reason=change_reason,
            created_at=datetime.now(UTC),
        )
        self._session.add(orm)
        await self._session.flush()
        return self._to_entity(orm)

    async def promote(self, prompt: Prompt) -> None:
        self._session.add(
            PromptPromotionORM(
                prompt_id=prompt.id,
                promoted_at=datetime.now(UTC),
            )
        )
