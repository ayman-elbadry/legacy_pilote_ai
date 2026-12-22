from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./runtime/legacypilot.db"
    data_dir: Path = Path("runtime")
    llm_provider: str = "groq"
    llm_model: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://127.0.0.1:11434"
    llm_temperature: float = Field(default=0, ge=0, le=2)
    llm_max_output_tokens: int = Field(default=2048, ge=256, le=8192)
    llm_rate_limit_retries: int = Field(default=3, ge=0, le=5)
    llm_structured_retries: int = Field(default=1, ge=0, le=2)
    llm_transport_retries: int = Field(default=1, ge=0, le=2)
    groq_response_mode: Literal["json", "tools"] = "json"
    groq_reasoning_effort: Literal["default", "none"] = "none"
    max_agent_iterations: int = Field(default=3, ge=1, le=10)
    max_tokens_per_run: int = Field(default=30000, ge=1000, le=1000000)
    llm_context_window_tokens: int | None = Field(default=None, ge=256)
    max_run_seconds: int = Field(default=600, ge=10, le=7200)
    sandbox_python2_image: str = "legacypilot-sandbox:py27"
    sandbox_python3_image: str = "legacypilot-sandbox:py3"
    sandbox_host_data_dir: str = ""
    test_runner: Literal["docker", "local", "static", "remote"] = "static"
    python2_path: str = ""
    python3_path: str = ""
    test_timeout_seconds: int = Field(default=20, ge=1, le=120)
    trusted_fixtures_only: bool = True
    api_token: str = ""
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_archive_bytes: int = 20 * 1024 * 1024
    max_expanded_bytes: int = 80 * 1024 * 1024
    max_files: int = 3000
    max_source_bytes: int = 512 * 1024

    def prepare(self):
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self


@lru_cache
def get_settings():
    return Settings().prepare()
