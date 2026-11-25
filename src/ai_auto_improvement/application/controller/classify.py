from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..schemas import ClassifyRequest, ClassifyResponse
from ..service.classify_service import ClassifyService


def get_router(service_dep: Callable) -> APIRouter:
    router = APIRouter()

    @router.post("/classify", response_model=ClassifyResponse)
    async def classify(
        body: ClassifyRequest,
        service: Annotated[ClassifyService, Depends(service_dep)],
    ) -> ClassifyResponse:
        try:
            intent, prompt_id = await service.classify(body.user_message)
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=str(e))
        return ClassifyResponse(intent=intent, prompt_id=prompt_id)

    return router
