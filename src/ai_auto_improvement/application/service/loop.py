import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from ...infrastructure.config.config import Config

logger = logging.getLogger(__name__)


# Internal to this module — not part of the public API of this service.
@dataclass
class LoopState:
    running: bool = False
    iteration: int = 0
    last_run: datetime | None = None
    last_error: str | None = None


state = LoopState()


async def run_loop(settings: Config) -> None:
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
            logger.info(
                "Loop iteration %d — no-op (not yet implemented)",
                state.iteration,
            )
    except asyncio.CancelledError:
        logger.info(
            "Improvement loop stopped after %d iterations",
            state.iteration,
        )
    finally:
        state.running = False
