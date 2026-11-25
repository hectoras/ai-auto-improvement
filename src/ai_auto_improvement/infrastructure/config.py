from pydantic import BaseModel


class Config(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./ai_auto_improvement.db"
    loop_interval_seconds: int = 30
    ollama_url: str = "http://localhost:11434/api/generate"
    core_model: str = "qwen2.5:1.5b"
    evaluator_model: str = "gemma3:12b"
