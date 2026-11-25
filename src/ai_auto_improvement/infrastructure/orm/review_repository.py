from sqlalchemy.ext.asyncio import AsyncSession

from .orm import ReviewORM, ReviewSampleORM


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(
        self,
        review: ReviewORM,
        review_samples: list[ReviewSampleORM],
    ) -> None:
        self._session.add(review)
        await self._session.flush()
        for rs in review_samples:
            rs.review_id = review.id
            self._session.add(rs)
