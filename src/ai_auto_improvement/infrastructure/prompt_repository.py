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
