import httpx

from .config.config import Config


class OllamaError(Exception):
    pass


class OllamaClient:
    def __init__(self, config: Config) -> None:
        self._url = config.ollama_url

    async def generate(self, model: str, prompt: str) -> str:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self._url,
                    json={"model": model, "prompt": prompt, "stream": False},
                    timeout=60.0,
                )
                response.raise_for_status()
                return response.json()["response"].strip()
        except httpx.TimeoutException as e:
            raise OllamaError(f"Ollama timed out: {e}") from e
        except httpx.HTTPStatusError as e:
            raise OllamaError(
                f"Ollama returned {e.response.status_code}"
            ) from e
        except httpx.RequestError as e:
            raise OllamaError(f"Ollama unreachable: {e}") from e
