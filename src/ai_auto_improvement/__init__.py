import logging

import uvicorn

from .infrastructure.config.config_provider import DotEnvConfigProvider

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)


def main() -> None:
    settings = DotEnvConfigProvider().load()
    uvicorn.run(
        "ai_auto_improvement.app:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_config=None,
    )
