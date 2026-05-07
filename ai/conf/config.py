import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class LLMConfig:
    api_key: str = field(default_factory=lambda: os.environ.get("LLM_API_KEY", ""))
    base_url: str = field(default_factory=lambda: os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"))
    model: str = field(default_factory=lambda: os.environ.get("LLM_MODEL", "gpt-4o-mini"))
    temperature: float = field(default_factory=lambda: float(os.environ.get("LLM_TEMPERATURE", "0.1")))
    max_tokens: int = field(default_factory=lambda: int(os.environ.get("LLM_MAX_TOKENS", "2048")))


@dataclass(frozen=True)
class DBConfig:
    host: str = field(default_factory=lambda: os.environ["DB_HOST"])
    port: int = field(default_factory=lambda: int(os.environ["DB_PORT"]))
    user: str = field(default_factory=lambda: os.environ["DB_USER"])
    password: str = field(default_factory=lambda: os.environ["DB_PASSWORD"])
    database: str = field(default_factory=lambda: os.environ["DB_NAME"])
    charset: str = "utf8mb4"


@dataclass(frozen=True)
class AppConfig:
    host: str = field(default_factory=lambda: os.environ.get("AI_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(os.environ.get("AI_PORT", "8001")))
    debug: bool = field(default_factory=lambda: os.environ.get("AI_DEBUG", "false").lower() == "true")


@dataclass(frozen=True)
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    db: DBConfig = field(default_factory=DBConfig)
    app: AppConfig = field(default_factory=AppConfig)


_config: Config | None = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config
