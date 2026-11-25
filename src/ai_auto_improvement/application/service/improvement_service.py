import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from ...infrastructure.ollama_client import OllamaClient
from ...infrastructure.orm.orm import ReviewORM, ReviewSampleORM
from ...infrastructure.orm.prompt_repository import PromptRepository
from ...infrastructure.orm.review_repository import ReviewRepository
from ...infrastructure.orm.sample_repository import SampleRepository

logger = logging.getLogger(__name__)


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
        classify_prompt: str,
        improve_prompt: str,
    ) -> None:
        self._evaluator_model_name = evaluator_model_name
        self._ollama = ollama
        self._prompt_repo = prompt_repo
        self._sample_repo = sample_repo
        self._review_repo = review_repo
        self._session = session
        self._classify_prompt = classify_prompt
        self._improve_prompt = improve_prompt

    async def run_cycle(self) -> None:
        # The entire cycle runs in a single transaction (one session, one
        # commit at the end). A crash at any point rolls back all writes,
        # leaving no partial state: unreviewed samples are picked up again
        # on the next tick.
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
                self._classify_prompt.format(message=sample.user_message),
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
                self._improve_prompt.format(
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
