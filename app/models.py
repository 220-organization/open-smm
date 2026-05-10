from __future__ import annotations

import datetime
import enum
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class JobStatus(str, enum.Enum):
    pending = "pending"
    downloading = "downloading"
    analyzing = "analyzing"
    rendering = "rendering"
    captioning = "captioning"
    awaiting_approval = "awaiting_approval"
    posting = "posting"
    posted = "posted"
    failed = "failed"
    rejected = "rejected"
    needs_clarification = "needs_clarification"


class CaptionPlatform(str, enum.Enum):
    tiktok = "tiktok"
    instagram = "instagram"


class ApprovalDecision(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    regenerate = "regenerate"


class PostPlatform(str, enum.Enum):
    instagram = "instagram"
    tiktok = "tiktok"


def caption_platform_key(platform: CaptionPlatform | str) -> str:
    """Normalize ORM value: asyncpg/SQLAlchemy may return str for PostgreSQL enums."""
    if isinstance(platform, str):
        return platform
    return platform.value


def caption_platform_enum(platform: CaptionPlatform | str) -> CaptionPlatform:
    if isinstance(platform, CaptionPlatform):
        return platform
    return CaptionPlatform(platform)


_job_status_enum = ENUM(
    *[e.value for e in JobStatus],
    name="job_status",
    create_type=False,
)
_caption_platform_enum = ENUM(
    *[e.value for e in CaptionPlatform],
    name="caption_platform",
    create_type=False,
)
_approval_decision_enum = ENUM(
    *[e.value for e in ApprovalDecision],
    name="approval_decision",
    create_type=False,
)
_post_platform_enum = ENUM(
    *[e.value for e in PostPlatform],
    name="post_platform",
    create_type=False,
)


class BrandVoice(Base):
    __tablename__ = "brand_voices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    tone: Mapped[str] = mapped_column(Text, nullable=False, default="")
    example_captions: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")
    )
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class MediaJob(Base):
    __tablename__ = "media_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    telegram_file_ids: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    raw_dir: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[JobStatus] = mapped_column(_job_status_enum, nullable=False, default=JobStatus.pending)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    analysis: Mapped[Optional["MediaAnalysis"]] = relationship(back_populates="job", uselist=False)
    video: Mapped[Optional["RenderedVideo"]] = relationship(back_populates="job", uselist=False)
    captions: Mapped[list["Caption"]] = relationship(back_populates="job")
    approval: Mapped[Optional["Approval"]] = relationship(back_populates="job", uselist=False)
    posts: Mapped[list["Post"]] = relationship(back_populates="job")


class MediaAnalysis(Base):
    __tablename__ = "media_analysis"

    job_id: Mapped[int] = mapped_column(ForeignKey("media_jobs.id", ondelete="CASCADE"), primary_key=True)
    subject: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mood: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    theme: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    story: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hook_idea: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quality_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped["MediaJob"] = relationship(back_populates="analysis")


class RenderedVideo(Base):
    __tablename__ = "rendered_videos"

    job_id: Mapped[int] = mapped_column(ForeignKey("media_jobs.id", ondelete="CASCADE"), primary_key=True)
    mp4_path: Mapped[str] = mapped_column(Text, nullable=False)
    duration_sec: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    render_params: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    byte_size: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped["MediaJob"] = relationship(back_populates="video")


class Caption(Base):
    __tablename__ = "captions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("media_jobs.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[CaptionPlatform] = mapped_column(_caption_platform_enum, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    hashtags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    suggested_sound: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lang: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped["MediaJob"] = relationship(back_populates="captions")


class Approval(Base):
    __tablename__ = "approvals"

    job_id: Mapped[int] = mapped_column(ForeignKey("media_jobs.id", ondelete="CASCADE"), primary_key=True)
    owner_chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    decision: Mapped[ApprovalDecision] = mapped_column(
        _approval_decision_enum, nullable=False, default=ApprovalDecision.pending
    )
    decided_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    telegram_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    job: Mapped["MediaJob"] = relationship(back_populates="approval")


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("media_jobs.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[PostPlatform] = mapped_column(_post_platform_enum, nullable=False)
    postiz_post_id: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    external_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="pending")
    posted_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_response: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped["MediaJob"] = relationship(back_populates="posts")
    metrics: Mapped[list["PostMetric"]] = relationship(back_populates="post")


class PostMetric(Base):
    __tablename__ = "post_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    views: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    likes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    comments: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    shares: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    fetched_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    post: Mapped["Post"] = relationship(back_populates="metrics")


class AiUsage(Base):
    __tablename__ = "ai_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AiFewShot(Base):
    __tablename__ = "ai_few_shots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_voice_id: Mapped[int] = mapped_column(ForeignKey("brand_voices.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[CaptionPlatform] = mapped_column(_caption_platform_enum, nullable=False)
    media_subject: Mapped[str] = mapped_column(Text, nullable=False, default="")
    original_caption: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approved_caption: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
