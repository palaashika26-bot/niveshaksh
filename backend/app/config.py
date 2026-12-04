from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: str = "development"
    app_name: str = "Niveshaksh API"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    backend_cors_origins: Annotated[list[str] | None, NoDecode] = None
    database_url: SecretStr | None = None
    session_signing_key: SecretStr | None = None
    session_max_age_seconds: int = Field(default=30 * 24 * 60 * 60, gt=0)
    max_upload_mb: int = Field(default=10, ge=1, le=10)
    llm_provider: Literal["openrouter", "ollama"] = "openrouter"
    llm_api_key: SecretStr | None = None
    llm_model: str = ""
    ollama_base_url: Literal["http://127.0.0.1:11434", "http://host.docker.internal:11434"] = "http://127.0.0.1:11434"
    tesseract_executable: str = "tesseract"
    ocr_languages: str = Field(default="eng", pattern=r"^[a-z_]+(?:\+[a-z_]+)*$")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def claim_provider_configured(self) -> bool:
        if self.llm_provider == "ollama":
            return self.app_env == "development" and bool(self.llm_model.strip())
        return bool(self.llm_api_key and self.llm_api_key.get_secret_value().strip() and self.llm_model.strip())

    @property
    def claim_provider_name(self) -> str:
        return "Ollama" if self.llm_provider == "ollama" else "OpenRouter"

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("backend_cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str] | None) -> list[str] | None:
        for origin in origins or []:
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username is not None
                or "*" in origin
                or any(character.isspace() for character in origin)
                or origin != f"{url.scheme}://{url.netloc}"
            ):
                raise ValueError("CORS entries must be exact HTTP(S) origins")
        return origins

    @property
    def cors_origins(self) -> list[str]:
        if self.backend_cors_origins is not None:
            return self.backend_cors_origins
        return ["http://localhost:3000"] if self.app_env == "development" else []
