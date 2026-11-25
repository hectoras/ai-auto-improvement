from dataclasses import dataclass
from datetime import datetime


@dataclass
class Prompt:
    prompt_text: str
    change_reason: str
    created_at: datetime
    id: int | None = None


@dataclass
class PromptPromotion:
    prompt_id: int
    promoted_at: datetime


@dataclass
class Review:
    prompt_id: int
    created_at: datetime
    id: int | None = None
    # None = pending, True = promoted, False = rejected
    promoted: bool | None = None


@dataclass
class Sample:
    prompt_id: int
    user_message: str
    computed_intent: str
    created_at: datetime
    id: int | None = None


@dataclass
class ReviewSample:
    review_id: int
    sample_id: int
    evaluator_intent: str
    is_correct: bool
