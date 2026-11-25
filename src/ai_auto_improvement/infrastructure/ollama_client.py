import httpx

from .config.config import Config


class OllamaClient:
    def __init__(self, config: Config) -> None:
        self._url = config.ollama_url

    async def generate(self, model: str, prompt: str) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self._url,
                json={"model": model, "prompt": prompt, "stream": False},
                timeout=60.0,
            )
            response.raise_for_status()
            return response.json()["response"].strip()
