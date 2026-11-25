from dataclasses import dataclass
from datetime import datetime


@dataclass
class Prompt:
    prompt_text: str
    change_reason: str
    created_at: datetime
    id: int | None = None


@dataclass
class Sample:
    prompt_id: int
    user_message: str
    computed_intent: str
    created_at: datetime
    id: int | None = None


@dataclass
class Review:
    prompt_id: int
    created_at: datetime
    promoted: bool | None = None
    id: int | None = None


@dataclass
class ReviewSample:
    sample_id: int
    evaluator_intent: str
    is_correct: bool
    review_id: int | None = None
