from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: str = Field(default="none", alias="LLM_PROVIDER")
    azure_openai_endpoint: str = Field(default="", alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_api_key: str = Field(default="", alias="AZURE_OPENAI_API_KEY")
    azure_openai_api_version: str = Field(default="2024-10-21", alias="AZURE_OPENAI_API_VERSION")
    azure_chat_deployment: str = Field(default="gpt-4o-mini", alias="AZURE_CHAT_DEPLOYMENT")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_chat_model: str = Field(default="gpt-4o-mini", alias="OPENAI_CHAT_MODEL")
    data_dir: Path = Field(default=Path("data"), alias="DATA_DIR")
    active_model_name: str = Field(default="support-assistant", alias="ACTIVE_MODEL_NAME")
    max_agent_steps: int = Field(default=6, alias="MAX_AGENT_STEPS")
    mlflow_tracking_uri: str = Field(default="", alias="MLFLOW_TRACKING_URI")
    mlflow_experiment: str = Field(default="ai-governance-fde-mvp", alias="MLFLOW_EXPERIMENT")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "governance.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
