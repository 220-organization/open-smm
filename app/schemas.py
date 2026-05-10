from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str = "ok"


class MediaJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_chat_id: int
    source_message_id: int
    status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class MediaAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: int
    subject: Optional[str] = None
    mood: Optional[str] = None
    theme: Optional[str] = None
    story: Optional[str] = None
    hook_idea: Optional[str] = None
    quality_ok: bool = True
    raw_json: Optional[dict[str, Any]] = None


class CaptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    platform: str
    body: str
    hashtags: list[str] = Field(default_factory=list)
    suggested_sound: Optional[str] = None
    lang: str = "en"


class RenderedVideoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: int
    mp4_path: str
    duration_sec: float
    width: int
    height: int
    byte_size: Optional[int] = None


class MediaJobDetail(BaseModel):
    job: MediaJobRead
    analysis: Optional[MediaAnalysisRead] = None
    video: Optional[RenderedVideoRead] = None
    captions: list[CaptionRead] = Field(default_factory=list)


class BrandVoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    tone: str
    example_captions: list[str] = Field(default_factory=list)
    active: bool


class BrandVoiceUpdate(BaseModel):
    name: Optional[str] = None
    tone: Optional[str] = None
    example_captions: Optional[list[str]] = None
    active: Optional[bool] = None


class PostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    platform: str
    postiz_post_id: Optional[str] = None
    external_url: Optional[str] = None
    status: str
    posted_at: Optional[datetime] = None
