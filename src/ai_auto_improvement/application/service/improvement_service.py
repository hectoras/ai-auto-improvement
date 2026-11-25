import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from ...infrastructure.ollama_client import OllamaClient
from ...infrastructure.orm.orm import ReviewORM, ReviewSampleORM
from ...infrastructure.orm.prompt_repository import PromptRepository
from ...infrastructure.orm.review_repository import ReviewRepository
from ...infrastructure.orm.sample_repository import SampleRepository

logger = logging.getLogger(__name__)

_EVALUATOR_CLASSIFY_PROMPT = """\
You are a student support classifier.
Classify the following student message into exactly one of these categories:
- academic_question
- enrollment
- financial_aid
- technical_issue
- mental_health
- library
- general

Respond with only the category name, nothing else.

Message: {message}"""

_EVALUATOR_IMPROVE_PROMPT = """\
You are an expert prompt engineer evaluating an LLM-based student support \
classifier.

## Task
Classify student messages into one of:
academic_question, enrollment, financial_aid, technical_issue, mental_health, \
library, general.

## Current prompt
\"\"\"
{current_prompt}
\"\"\"

## Currently passing cases (try to keep these correct)
{passing_lines}

## Failing cases (need fixing)
{failing_lines}

Analyze the failures, identify the pattern, and propose an improved prompt.
Overall accuracy matters most: it is fine if a previously passing message is
reclassified differently, as long as the net result is fewer errors.

Respond in exactly this format:
DIAGNOSIS: <one sentence explaining the failure pattern>
IMPROVED_PROMPT: <full improved prompt, keeping {{message}} as placeholder>\
"""


def _parse_improved_prompt(response: str) -> str:
    if "IMPROVED_PROMPT:" not in response:
        return ""
    extracted = response.split("IMPROVED_PROMPT:", 1)[1].strip()
    return extracted.strip('"""').strip()


class ImprovementService:
    def __init__(
        self,
        evaluator_model_name: str,
        ollama: OllamaClient,
        prompt_repo: PromptRepository,
        sample_repo: SampleRepository,
        review_repo: ReviewRepository,
        session: AsyncSession,
    ) -> None:
        self._evaluator_model_name = evaluator_model_name
        self._ollama = ollama
        self._prompt_repo = prompt_repo
        self._sample_repo = sample_repo
        self._review_repo = review_repo
        self._session = session

    async def run_cycle(self) -> None:
        prompt = await self._prompt_repo.get_active()
        if prompt is None:
            logger.warning("No active prompt, skipping cycle")
            return

        samples = await self._sample_repo.get_unreviewed(prompt)
        if not samples:
            logger.info("No unreviewed samples, skipping cycle")
            return

        logger.info(
            "Evaluating %d unreviewed sample(s) for prompt id=%d",
            len(samples),
            prompt.id,
        )

        review = ReviewORM(
            prompt_id=prompt.id,
            promoted=None,
            created_at=datetime.now(UTC),
        )
        review_samples: list[ReviewSampleORM] = []

        for sample in samples:
            evaluator_intent = await self._ollama.generate(
                self._evaluator_model_name,
                _EVALUATOR_CLASSIFY_PROMPT.format(message=sample.user_message),
            )
            evaluator_intent = evaluator_intent.lower().strip()
            is_correct = evaluator_intent == sample.computed_intent
            review_samples.append(
                ReviewSampleORM(
                    review_id=0,  # filled by ReviewRepository.save
                    sample_id=sample.id,
                    evaluator_intent=evaluator_intent,
                    is_correct=is_correct,
                )
            )

        await self._review_repo.save(review, review_samples)

        paired = list(zip(samples, review_samples))
        incorrect = [(s, rs) for s, rs in paired if not rs.is_correct]

        if incorrect:
            passing_lines = "\n".join(
                f'- "{s.user_message}" → {rs.evaluator_intent}'
                for s, rs in paired
                if rs.is_correct
            )
            failing_lines = "\n".join(
                f'- "{s.user_message}" → got {s.computed_intent},'
                f" expected {rs.evaluator_intent}"
                for s, rs in incorrect
            )
            raw = await self._ollama.generate(
                self._evaluator_model_name,
                _EVALUATOR_IMPROVE_PROMPT.format(
                    current_prompt=prompt.prompt_text,
                    passing_lines=passing_lines or "(none)",
                    failing_lines=failing_lines,
                ),
            )
            new_prompt_text = _parse_improved_prompt(raw)
            if not new_prompt_text:
                logger.warning(
                    "Could not parse IMPROVED_PROMPT from evaluator response"
                )
                review.promoted = False
            else:
                new_prompt = await self._prompt_repo.save(
                    prompt_text=new_prompt_text,
                    change_reason=(
                        f"evaluator found {len(incorrect)}/{len(samples)}"
                        " misclassified samples"
                    ),
                )
                await self._prompt_repo.promote(new_prompt)
                review.promoted = True
                logger.info(
                    "Promoted new prompt id=%d (%d/%d misclassified)",
                    new_prompt.id,
                    len(incorrect),
                    len(samples),
                )
        else:
            review.promoted = False
            logger.info(
                "All %d sample(s) correctly classified, no promotion",
                len(samples),
            )

        await self._session.commit()
