import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from ...infrastructure.config.config import Config
from ...infrastructure.db.db import session_context
from ...infrastructure.ollama_client import OllamaClient
from ...infrastructure.orm.prompt_repository import PromptRepository
from ...infrastructure.orm.review_repository import ReviewRepository
from ...infrastructure.orm.sample_repository import SampleRepository
from .improvement_service import ImprovementService

logger = logging.getLogger(__name__)


# Internal to this module — not part of the public API of this service.
@dataclass
class LoopState:
    running: bool = False
    iteration: int = 0
    last_run: datetime | None = None
    last_error: str | None = None


state = LoopState()


async def run_loop(
    settings: Config, classify_prompt: str, improve_prompt: str
) -> None:
    state.running = True
    logger.info(
        "Improvement loop started (interval=%ds)",
        settings.loop_interval_seconds,
    )
    try:
        while True:
            await asyncio.sleep(settings.loop_interval_seconds)

            state.iteration += 1
            state.last_run = datetime.now(UTC)
            state.last_error = None

            try:
                async with session_context() as session:
                    service = ImprovementService(
                        evaluator_model_name=settings.evaluator_model,
                        ollama=OllamaClient(settings),
                        prompt_repo=PromptRepository(session),
                        sample_repo=SampleRepository(session),
                        review_repo=ReviewRepository(session),
                        session=session,
                        classify_prompt=classify_prompt,
                        improve_prompt=improve_prompt,
                    )
                    await service.run_cycle()
            except Exception as e:
                state.last_error = str(e)
                logger.exception(
                    "Loop iteration %d failed: %s",
                    state.iteration,
                    e,
                )
    except asyncio.CancelledError:
        logger.info(
            "Improvement loop stopped after %d iterations",
            state.iteration,
        )
    finally:
        state.running = False
