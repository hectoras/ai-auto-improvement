from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CheckDetail(BaseModel):
    model_config = ConfigDict(strict=True)

    status: str
    component_type: str
    time: datetime
    output: str | None = None


class HealthResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    status: str
    version: str
    service_id: str
    description: str
    checks: dict[str, list[CheckDetail]]
