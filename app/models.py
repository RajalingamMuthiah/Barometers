from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    status: str = Field(default="ok")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = Field(default="bearer")


class UserSignup(BaseModel):
    email: str
    password: str = Field(min_length=8)
    role: str = Field(min_length=1)
    outlet_id: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized or "@" not in normalized:
            raise ValueError("email must be valid")
        return normalized


class UserLogin(BaseModel):
    email: str
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized or "@" not in normalized:
            raise ValueError("email must be valid")
        return normalized


class TokenData(BaseModel):
    user_id: str
    outlet_id: str
    role: str
    exp: int


class InventoryItemCreate(BaseModel):
    name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)

    @field_validator("name", "unit")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("value must not be empty")
        return normalized

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, values: list[str]) -> list[str]:
        return [value.strip() for value in values if value.strip()]


class InventoryItemResponse(BaseModel):
    id: str
    name: str
    unit: str
    aliases: list[str] = Field(default_factory=list)


class StockCountSessionResponse(BaseModel):
    id: str
    status: Literal["in_progress", "finalized"]
    started_at: datetime
    finalized_at: datetime | None = None
    outlet_id: str


class StockCountSummaryResponse(BaseModel):
    id: str
    status: Literal["in_progress", "finalized"]
    started_at: datetime
    finalized_at: datetime | None = None
    line_count: int
    flagged_count: int


class StockCountLineResponse(BaseModel):
    line_id: str
    count_id: str
    created_at: datetime
    item: str | None = None
    quantity: float | int | None = None
    unit: str | None = None
    location: str | None = None
    matched_item_id: str | None = None
    confidence: float = 0.0
    flagged: bool = True


class StockCountDetailResponse(BaseModel):
    session: StockCountSessionResponse
    lines: list[StockCountLineResponse]


class VoiceLineInput(BaseModel):
    spoken_text: str = Field(min_length=1)

    @field_validator("spoken_text")
    @classmethod
    def validate_spoken_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("spoken_text must not be empty")
        return normalized


class AddLineInput(BaseModel):
    item: str = Field(min_length=1)
    qty: int = Field(gt=0)
    unit: str | None = None
    location: str | None = None

    @field_validator("item")
    @classmethod
    def validate_item(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("item must not be empty")
        return normalized

    @field_validator("unit", "location")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class LineCorrectionInput(BaseModel):
    quantity: float | int
    unit: str = Field(min_length=1)
    matched_item_id: str = Field(min_length=1)

    @field_validator("unit", "matched_item_id")
    @classmethod
    def validate_required_text_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("value must not be empty")
        return normalized


class TextPayload(BaseModel):
    text: str


class MatchRequest(BaseModel):
    left: str
    right: str


class MatchResponse(BaseModel):
    score: float


class SpeechSynthesisRequest(BaseModel):
    text: str
    voice: str = Field(default="en-US-AriaNeural")


class VoiceSpeakInput(BaseModel):
    text: str = Field(min_length=1, max_length=160)
    language: str = Field(default="en", min_length=2, max_length=2)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("text must not be empty")
        return normalized

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"en", "hi"}:
            raise ValueError("language must be 'en' or 'hi'")
        return normalized


class SpeechToTextResponse(BaseModel):
    transcript: str