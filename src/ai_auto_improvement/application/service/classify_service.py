import logging
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ...infrastructure.ollama_client import OllamaClient
from ...infrastructure.orm.orm import SampleORM
from ...infrastructure.orm.prompt_repository import PromptRepository

logger = logging.getLogger(__name__)

VALID_INTENTS = frozenset(
    {
        "academic_question",
        "enrollment",
        "financial_aid",
        "technical_issue",
        "mental_health",
        "library",
        "general",
    }
)


class ClassifyService:
    def __init__(
        self,
        core_model_name: str,
        ollama: OllamaClient,
        prompt_repo: PromptRepository,
        session: AsyncSession,
    ) -> None:
        self._core_model_name = core_model_name
        self._ollama = ollama
        self._prompt_repo = prompt_repo
        self._session = session

    async def classify(self, user_message: str) -> tuple[str, int]:
        prompt = await self._prompt_repo.get_active()
        if prompt is None:
            raise RuntimeError("No active prompt found")

        formatted = prompt.prompt_text.replace("{message}", user_message)
        intent = await self._ollama.generate(self._core_model_name, formatted)
        intent = intent.lower().strip()

        if intent not in VALID_INTENTS:
            logger.warning(
                "Unexpected intent %r from model, defaulting to 'general'",
                intent,
            )
            intent = "general"

        sample = SampleORM(
            prompt_id=prompt.id,
            user_message=user_message,
            computed_intent=intent,
            created_at=datetime.now(UTC),
        )
        self._session.add(sample)
        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            logger.debug(
                "Sample already exists for prompt_id=%d, skipping",
                prompt.id,
            )

        return intent, prompt.id
