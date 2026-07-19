from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict
from pydantic import Field
from pydantic import ValidationError
from pydantic import field_validator

import os


load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    mongodb_uri: str = Field(alias="MONGODB_URI")
    jwt_secret: str = Field(alias="JWT_SECRET")
    groq_api_key: str = Field(alias="GROQ_API_KEY")
    database_name: str = Field(default="barometers", alias="MONGODB_DB_NAME")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    groq_stt_model: str = Field(default="whisper-large-v3", alias="GROQ_STT_MODEL")

    @field_validator("mongodb_uri", "jwt_secret", "groq_api_key")
    @classmethod
    def validate_required_secret(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must be set in the environment")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings.model_validate(os.environ)
    except ValidationError as exc:
        raise RuntimeError("Invalid application configuration") from exc