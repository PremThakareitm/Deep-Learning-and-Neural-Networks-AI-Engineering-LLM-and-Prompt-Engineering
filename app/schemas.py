from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from .config import settings


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("content must not be blank")
        if len(v) > settings.max_input_chars:
            raise ValueError(f"content exceeds {settings.max_input_chars} characters")
        return v


class ChatRequest(BaseModel):
    messages: List[Message] = Field(..., min_length=1, max_length=20)
    max_tokens: int = Field(256, ge=1, le=settings.max_tokens_limit)
    temperature: float = Field(0.7, ge=0.0, le=2.0)


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=settings.max_input_chars)
    max_tokens: int = Field(256, ge=1, le=settings.max_tokens_limit)
    temperature: float = Field(0.7, ge=0.0, le=2.0)

    @field_validator("prompt")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prompt must not be blank")
        return v


class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class InferenceResponse(BaseModel):
    id: str
    output: str
    model: str
    provider: str
    prompt_version: str
    generated_by: str = "LLM"  # transparency: output is machine-generated, not verified
    disclaimer: str = "AI-generated text. Verify important facts independently."
    latency_ms: float
    usage: Usage
    rate_limit_remaining: Optional[int] = None


class ErrorResponse(BaseModel):
    error: str
    detail: object = None
    request_id: Optional[str] = None
