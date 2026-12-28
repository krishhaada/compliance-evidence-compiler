from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal
ROOT = Path(__file__).resolve().parents[1]
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    var_dir: Path = ROOT / "var"
    auth_mode: str = "dev"
    model_mode: Literal["offline", "live", "ollama"] = "offline"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    ollama_model: str = "qwen3:8b"
    max_file_size_mb: int = 20
    max_files_per_assessment: int = 40
    max_tool_calls_per_control: int = 8
    max_retries: int = 2
    model_timeout_seconds: int = 60
    run_token_budget: int = 250000
    session_secret: str = ""
settings = Settings()
