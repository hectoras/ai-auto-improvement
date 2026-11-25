import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from .application.controller.classify import get_router as get_classify_router
from .application.controller.health import get_router as get_health_router
from .application.controller.prompts import get_router as get_prompts_router
from .application.controller.samples import get_router as get_samples_router
from .application.service.classify_service import ClassifyService
from .application.service.loop import run_loop
from .infrastructure.config.config import Config
from .infrastructure.config.config_provider import (
    DotEnvConfigProvider,
    get_config,
)
from .infrastructure.db.db import get_session, init_db, session_context
from .infrastructure.db.db_seeder import seed
from .infrastructure.ollama_client import OllamaClient
from .infrastructure.orm.prompt_repository import PromptRepository
from .infrastructure.orm.review_repository import ReviewRepository
from .infrastructure.orm.sample_repository import SampleRepository

logger = logging.getLogger(__name__)


def get_ollama_client(
    config: Annotated[Config, Depends(get_config)],
) -> OllamaClient:
    return OllamaClient(config)


def get_prompt_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PromptRepository:
    return PromptRepository(session)


def get_sample_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SampleRepository:
    return SampleRepository(session)


def get_review_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReviewRepository:
    return ReviewRepository(session)


def get_classify_service(
    config: Annotated[Config, Depends(get_config)],
    ollama: Annotated[OllamaClient, Depends(get_ollama_client)],
    prompt_repo: Annotated[PromptRepository, Depends(get_prompt_repository)],
    sample_repo: Annotated[SampleRepository, Depends(get_sample_repository)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ClassifyService:
    return ClassifyService(
        core_model_name=config.core_model,
        ollama=ollama,
        prompt_repo=prompt_repo,
        sample_repo=sample_repo,
        session=session,
    )


def _load_prompt(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Required prompt file not found: {path}")
    return path.read_text(encoding="utf-8")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = DotEnvConfigProvider().load()
    await init_db(settings)
    async with session_context() as session:
        await seed(session)

    prompts_dir = Path("prompts")
    classify_prompt = _load_prompt(prompts_dir / "evaluator_classify.txt")
    improve_prompt = _load_prompt(prompts_dir / "evaluator_improve.txt")

    loop_task = asyncio.create_task(
        run_loop(settings, classify_prompt, improve_prompt)
    )
    yield

    loop_task.cancel()
    with suppress(asyncio.CancelledError):
        await loop_task


app = FastAPI(title="AI Auto Improvement", lifespan=lifespan)
app.include_router(get_health_router())
app.include_router(get_classify_router(get_classify_service))
app.include_router(get_prompts_router(get_prompt_repository))
app.include_router(
    get_samples_router(
        get_sample_repository, get_review_repository, get_prompt_repository
    )
)
