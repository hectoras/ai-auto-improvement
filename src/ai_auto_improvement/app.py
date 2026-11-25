import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from .application.controller.health import router as health_router
from .application.service.loop import run_loop
from .infrastructure.config_provider import DotEnvConfigProvider
from .infrastructure.db import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = DotEnvConfigProvider().load()
    await init_db(settings)

    loop_task = asyncio.create_task(run_loop(settings))
    yield

    loop_task.cancel()
    with suppress(asyncio.CancelledError):
        await loop_task


app = FastAPI(title="AI Auto Improvement", lifespan=lifespan)
app.include_router(health_router)
