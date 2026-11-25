from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.entities import Review, ReviewSample, Sample
from .orm import ReviewORM, ReviewSampleORM


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(
        self,
        review: Review,
        review_samples: list[ReviewSample],
    ) -> None:
        orm = ReviewORM(
            prompt_id=review.prompt_id,
            promoted=review.promoted,
            created_at=review.created_at,
        )
        self._session.add(orm)
        await self._session.flush()
        review.id = orm.id
        for rs in review_samples:
            self._session.add(
                ReviewSampleORM(
                    review_id=orm.id,
                    sample_id=rs.sample_id,
                    evaluator_intent=rs.evaluator_intent,
                    is_correct=rs.is_correct,
                )
            )

    async def get_for_samples(
        self, samples: list[Sample]
    ) -> dict[int, ReviewSample]:
        if not samples:
            return {}
        ids = [s.id for s in samples]
        result = await self._session.execute(
            select(ReviewSampleORM).where(ReviewSampleORM.sample_id.in_(ids))
        )
        return {
            orm.sample_id: ReviewSample(
                review_id=orm.review_id,
                sample_id=orm.sample_id,
                evaluator_intent=orm.evaluator_intent,
                is_correct=orm.is_correct,
            )
            for orm in result.scalars().all()
        }
