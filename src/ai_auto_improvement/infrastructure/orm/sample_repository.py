from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .orm import PromptORM, ReviewSampleORM, SampleORM


class SampleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_all(
        self, offset: int = 0, limit: int = 20
    ) -> list[SampleORM]:
        result = await self._session.execute(
            select(SampleORM)
            .order_by(SampleORM.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_unreviewed(self, prompt: PromptORM) -> list[SampleORM]:
        result = await self._session.execute(
            select(SampleORM)
            .outerjoin(
                ReviewSampleORM,
                ReviewSampleORM.sample_id == SampleORM.id,
            )
            .where(
                SampleORM.prompt_id == prompt.id,
                ReviewSampleORM.sample_id.is_(None),
            )
        )
        return list(result.scalars().all())
