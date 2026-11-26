from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.entities import Prompt, Sample
from .orm import ReviewSampleORM, SampleORM


class SampleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(orm: SampleORM) -> Sample:
        return Sample(
            id=orm.id,
            prompt_id=orm.prompt_id,
            user_message=orm.user_message,
            computed_intent=orm.computed_intent,
            created_at=orm.created_at,
        )

    async def exists(self, prompt_id: int, user_message: str) -> bool:
        result = await self._session.execute(
            select(SampleORM.id).where(
                SampleORM.prompt_id == prompt_id,
                SampleORM.user_message == user_message,
            )
        )
        return result.scalar_one_or_none() is not None

    async def save(self, sample: Sample) -> Sample:
        orm = SampleORM(
            prompt_id=sample.prompt_id,
            user_message=sample.user_message,
            computed_intent=sample.computed_intent,
            created_at=sample.created_at,
        )
        self._session.add(orm)
        await self._session.flush()
        return self._to_entity(orm)

    async def get_all(self, offset: int = 0, limit: int = 20) -> list[Sample]:
        result = await self._session.execute(
            select(SampleORM)
            .order_by(SampleORM.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return [self._to_entity(orm) for orm in result.scalars().all()]

    async def get_unreviewed(self, prompt: Prompt) -> list[Sample]:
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
        return [self._to_entity(orm) for orm in result.scalars().all()]
