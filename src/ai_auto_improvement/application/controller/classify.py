import logging
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ...infrastructure.ollama_client import OllamaError
from ..schemas import ClassifyRequest, ClassifyResponse
from ..service.classify_service import ClassifyService

logger = logging.getLogger(__name__)


def get_router(service_dep: Callable) -> APIRouter:
    router = APIRouter()

    @router.post("/process", response_model=ClassifyResponse)
    async def classify(
        body: ClassifyRequest,
        service: Annotated[ClassifyService, Depends(service_dep)],
    ) -> ClassifyResponse:
        try:
            intent, prompt_id = await service.classify(body.user_message)
        except RuntimeError as e:
            logger.error("No active prompt: %s", e)
            raise HTTPException(status_code=503, detail=str(e))
        except OllamaError as e:
            logger.error("Ollama error during /process: %s", e)
            raise HTTPException(
                status_code=503, detail="LLM provider unavailable"
            )
        return ClassifyResponse(intent=intent, prompt_id=prompt_id)

    return router
