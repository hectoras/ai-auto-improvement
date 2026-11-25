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


class PromptRecord(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int
    prompt_text: str
    change_reason: str
    created_at: datetime
    is_active: bool


class SampleRecord(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int
    prompt_id: int
    user_message: str
    computed_intent: str
    created_at: datetime


class ReviewSampleRecord(BaseModel):
    model_config = ConfigDict(strict=True)

    evaluator_intent: str
    is_correct: bool


class SampleListItem(BaseModel):
    model_config = ConfigDict(strict=True)

    sample: SampleRecord
    prompt: PromptRecord
    review_sample: ReviewSampleRecord | None = None


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(strict=True)

    user_message: str


class ClassifyResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    intent: str
    prompt_id: int
