import httpx
import pytest
import respx

from ai_auto_improvement.infrastructure.config.config import Config
from ai_auto_improvement.infrastructure.ollama_client import (
    OllamaClient,
    OllamaError,
)

OLLAMA_URL = "http://localhost:11434/api/generate"


def make_client() -> OllamaClient:
    return OllamaClient(Config(ollama_url=OLLAMA_URL))


@respx.mock
async def test_generate_returns_stripped_response():
    respx.post(OLLAMA_URL).mock(
        return_value=httpx.Response(
            200, json={"response": "  technical_issue  "}
        )
    )
    result = await make_client().generate("model", "prompt")
    assert result == "technical_issue"


@respx.mock
async def test_timeout_raises_ollama_error():
    respx.post(OLLAMA_URL).mock(
        side_effect=httpx.TimeoutException("timed out")
    )
    with pytest.raises(OllamaError, match="timed out"):
        await make_client().generate("model", "prompt")


@respx.mock
async def test_connection_error_raises_ollama_error():
    respx.post(OLLAMA_URL).mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    with pytest.raises(OllamaError, match="unreachable"):
        await make_client().generate("model", "prompt")


@respx.mock
async def test_http_error_raises_ollama_error():
    respx.post(OLLAMA_URL).mock(
        return_value=httpx.Response(404, text="model not found")
    )
    with pytest.raises(OllamaError, match="404"):
        await make_client().generate("model", "prompt")
