import logging
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.entities import Sample
from ...domain.intent import Intent
from ...infrastructure.ollama_client import OllamaClient
from ...infrastructure.orm.prompt_repository import PromptRepository
from ...infrastructure.orm.sample_repository import SampleRepository

logger = logging.getLogger(__name__)


class ClassifyService:
    def __init__(
        self,
        core_model_name: str,
        ollama: OllamaClient,
        prompt_repo: PromptRepository,
        sample_repo: SampleRepository,
        session: AsyncSession,
    ) -> None:
        self._core_model_name = core_model_name
        self._ollama = ollama
        self._prompt_repo = prompt_repo
        self._sample_repo = sample_repo
        self._session = session

    async def classify(self, user_message: str) -> tuple[str, int]:
        prompt = await self._prompt_repo.get_active()
        if prompt is None:
            raise RuntimeError("No active prompt found")

        formatted = prompt.prompt_text.replace("{message}", user_message)
        raw = await self._ollama.generate(self._core_model_name, formatted)
        intent = Intent.from_str(raw)
        if intent == Intent.GENERAL and raw.lower().strip() != Intent.GENERAL:
            logger.warning(
                "Unexpected intent %r from model, defaulting to 'general'",
                raw,
            )

        await self._sample_repo.save(
            Sample(
                prompt_id=prompt.id,
                user_message=user_message,
                computed_intent=intent.value,
                created_at=datetime.now(UTC),
            )
        )
        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            logger.debug(
                "Sample already exists for prompt_id=%d, skipping",
                prompt.id,
            )

        return intent.value, prompt.id
