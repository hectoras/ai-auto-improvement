import os
from functools import lru_cache

from dotenv import dotenv_values

from .config import Config


class DotEnvConfigProvider:
    def __init__(self, env_file: str = ".env") -> None:
        self._env_file = env_file

    def load(self) -> Config:
        file_values = {
            k.lower(): v for k, v in dotenv_values(self._env_file).items()
        }
        env_overrides = {k.lower(): v for k, v in os.environ.items()}
        field_names = set(Config.model_fields)
        merged = {
            k: v
            for k, v in {**file_values, **env_overrides}.items()
            if k in field_names
        }
        return Config(**merged)


@lru_cache
def get_config() -> Config:
    """FastAPI Depends — cached after first call."""
    return DotEnvConfigProvider().load()
