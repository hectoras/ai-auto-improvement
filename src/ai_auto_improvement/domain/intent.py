from enum import Enum


class Intent(str, Enum):
    ACADEMIC_QUESTION = "academic_question"
    ENROLLMENT = "enrollment"
    FINANCIAL_AID = "financial_aid"
    TECHNICAL_ISSUE = "technical_issue"
    MENTAL_HEALTH = "mental_health"
    LIBRARY = "library"
    GENERAL = "general"

    @classmethod
    def from_str(cls, value: str) -> "Intent":
        """Returns the matching intent, or GENERAL for unrecognised values."""
        try:
            return cls(value.lower().strip())
        except ValueError:
            return cls.GENERAL
