import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from .application.controller.classify import get_router as get_classify_router
from .application.controller.health import get_router as get_health_router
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

logger = logging.getLogger(__name__)


def get_ollama_client(
    config: Annotated[Config, Depends(get_config)],
) -> OllamaClient:
    return OllamaClient(config)


def get_prompt_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PromptRepository:
    return PromptRepository(session)


def get_classify_service(
    config: Annotated[Config, Depends(get_config)],
    ollama: Annotated[OllamaClient, Depends(get_ollama_client)],
    prompt_repo: Annotated[PromptRepository, Depends(get_prompt_repository)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ClassifyService:
    return ClassifyService(
        core_model_name=config.core_model,
        ollama=ollama,
        prompt_repo=prompt_repo,
        session=session,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = DotEnvConfigProvider().load()
    await init_db(settings)
    async with session_context() as session:
        await seed(session)

    loop_task = asyncio.create_task(run_loop(settings))
    yield

    loop_task.cancel()
    with suppress(asyncio.CancelledError):
        await loop_task


app = FastAPI(title="AI Auto Improvement", lifespan=lifespan)
app.include_router(get_health_router())
app.include_router(get_classify_router(get_classify_service))
