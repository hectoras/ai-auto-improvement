from datetime import UTC, datetime

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ..schemas import CheckDetail, HealthResponse
from ..service.loop import state as loop_state


def get_router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse)
    async def health() -> JSONResponse:
        now = datetime.now(UTC)

        loop_status = "pass" if loop_state.running else "warn"
        loop_check = CheckDetail(
            status=loop_status,
            component_type="component",
            time=loop_state.last_run or now,
            output=loop_state.last_error,
        )

        overall = "pass" if loop_status == "pass" else "warn"

        body = HealthResponse(
            status=overall,
            version="1",
            service_id="ai-auto-improvement",
            description="LearnWise AI auto-improvement service",
            checks={"loop:status": [loop_check]},
        )

        status_code = 200 if overall != "fail" else 503
        return JSONResponse(
            content=body.model_dump(mode="json"),
            status_code=status_code,
            media_type="application/health+json",
        )

    return router
