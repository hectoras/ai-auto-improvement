import pytest


def pytest_collection_modifyitems(items):
    for item in items:
        if item.get_closest_marker("e2e"):
            item.add_marker(
                pytest.mark.skipif(
                    not _ollama_available(),
                    reason="Ollama not available",
                )
            )


def _ollama_available() -> bool:
    import httpx

    try:
        httpx.get("http://localhost:11434", timeout=2.0)
        return True
    except Exception:
        return False
