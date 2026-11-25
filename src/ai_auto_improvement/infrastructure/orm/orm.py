from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.db import Base


class PromptORM(Base):
    __tablename__ = "prompt"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    promotions: Mapped[list["PromptPromotionORM"]] = relationship(
        back_populates="prompt"
    )
    reviews: Mapped[list["ReviewORM"]] = relationship(back_populates="prompt")
    samples: Mapped[list["SampleORM"]] = relationship(back_populates="prompt")


class PromptPromotionORM(Base):
    __tablename__ = "prompt_promotion"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompt.id"), nullable=False
    )
    promoted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    prompt: Mapped[PromptORM] = relationship(back_populates="promotions")


class ReviewORM(Base):
    __tablename__ = "review"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompt.id"), nullable=False
    )
    promoted: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    prompt: Mapped[PromptORM] = relationship(back_populates="reviews")
    review_samples: Mapped[list["ReviewSampleORM"]] = relationship(
        back_populates="review"
    )


class SampleORM(Base):
    __tablename__ = "sample"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    prompt_id: Mapped[int] = mapped_column(
        ForeignKey("prompt.id"), nullable=False
    )
    user_message: Mapped[str] = mapped_column(Text, nullable=False)
    computed_intent: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "prompt_id", "user_message", name="uq_sample_prompt_message"
        ),
    )

    prompt: Mapped[PromptORM] = relationship(back_populates="samples")
    review_samples: Mapped[list["ReviewSampleORM"]] = relationship(
        back_populates="sample"
    )


class ReviewSampleORM(Base):
    __tablename__ = "review_sample"

    review_id: Mapped[int] = mapped_column(
        ForeignKey("review.id"), primary_key=True
    )
    sample_id: Mapped[int] = mapped_column(
        ForeignKey("sample.id"), primary_key=True
    )
    evaluator_intent: Mapped[str] = mapped_column(String(64), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)

    review: Mapped[ReviewORM] = relationship(back_populates="review_samples")
    sample: Mapped[SampleORM] = relationship(back_populates="review_samples")
