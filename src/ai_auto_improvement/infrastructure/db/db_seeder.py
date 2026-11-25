import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..orm.orm import PromptORM, PromptPromotionORM

logger = logging.getLogger(__name__)

INITIAL_PROMPT = """\
You are a student support classifier.
Classify the following student message into exactly one of these categories:
- academic_question
- enrollment
- financial_aid
- technical_issue
- mental_health
- library
- general

Respond with only the category name, nothing else.

Message: {message}\
"""


async def seed(session: AsyncSession) -> None:
    count = await session.scalar(select(func.count()).select_from(PromptORM))
    if count:
        logger.info("DB already seeded (%d prompt(s)), skipping", count)
        return

    now = datetime.now(UTC)
    prompt = PromptORM(
        prompt_text=INITIAL_PROMPT,
        change_reason="initial seed",
        created_at=now,
    )
    session.add(prompt)
    await session.flush()

    promotion = PromptPromotionORM(prompt_id=prompt.id, promoted_at=now)
    session.add(promotion)
    await session.commit()

    logger.info("Seeded initial prompt (id=%d)", prompt.id)
