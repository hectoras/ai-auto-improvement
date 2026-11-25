from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .orm import PromptORM, PromptPromotionORM


class PromptRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active(self) -> PromptORM | None:
        result = await self._session.execute(
            select(PromptORM)
            .join(
                PromptPromotionORM,
                PromptPromotionORM.prompt_id == PromptORM.id,
            )
            .order_by(PromptPromotionORM.promoted_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def save(self, prompt_text: str, change_reason: str) -> PromptORM:
        prompt = PromptORM(
            prompt_text=prompt_text,
            change_reason=change_reason,
            created_at=datetime.now(UTC),
        )
        self._session.add(prompt)
        await self._session.flush()
        return prompt

    async def get_all(self) -> list[PromptORM]:
        result = await self._session.execute(
            select(PromptORM).order_by(PromptORM.id.asc())
        )
        return list(result.scalars().all())

    async def promote(self, prompt: PromptORM) -> None:
        self._session.add(
            PromptPromotionORM(
                prompt_id=prompt.id,
                promoted_at=datetime.now(UTC),
            )
        )
