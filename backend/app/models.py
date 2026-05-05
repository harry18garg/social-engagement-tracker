"""Pydantic schemas for the public API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["meta_facebook", "meta_instagram", "youtube", "linkedin", "x"]


class EngagementPoint(BaseModel):
    date: str
    likes: int
    comments: int
    shares: int
    impressions: int


class Post(BaseModel):
    id: str
    platform: Platform
    author: str
    posted_at: datetime
    text: str
    likes: int
    comments: int
    shares: int
    impressions: int
    url: str | None = None
    sentiment: Literal["positive", "neutral", "negative"] | None = None


class PlatformSummary(BaseModel):
    platform: Platform
    followers: int
    posts_30d: int
    engagement_rate: float = Field(description="Engagement / impressions, percent")
    delta_pct: float = Field(description="Week-over-week change, percent")


class DashboardResponse(BaseModel):
    generated_at: datetime
    summaries: list[PlatformSummary]
    timeseries: list[EngagementPoint]
    top_posts: list[Post]
    posts: list[Post] = []


class InsightResponse(BaseModel):
    headline: str
    bullets: list[str]
    recommended_actions: list[str]


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[str] = []


class SettingsPayload(BaseModel):
    platforms: dict
    ai: dict
    refresh_minutes: int = 60
