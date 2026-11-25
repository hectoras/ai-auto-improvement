from datetime import datetime

from pydantic import BaseModel, ConfigDict

# model_config here is pydantic's own schema configuration (strict type
# validation). It is unrelated to our infrastructure.config.Config class.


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


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(strict=True)

    user_message: str


class ClassifyResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    intent: str
    prompt_id: int
