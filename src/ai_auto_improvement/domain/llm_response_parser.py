class LLMResponseParser:
    @staticmethod
    def parse_improved_prompt(response: str) -> str | None:
        """Extracts the improved prompt text, or None if not present."""
        if "IMPROVED_PROMPT:" not in response:
            return None
        extracted = response.split("IMPROVED_PROMPT:", 1)[1].strip()
        return extracted.strip('"""').strip() or None
