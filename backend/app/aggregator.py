"""Combines connector output into the dashboard payload."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from .ai import annotate_sentiment
from .config import load_settings
from .connectors import MetaConnector, YouTubeConnector
from .db import compute_timeseries, record_snapshots
from .models import DashboardResponse, EngagementPoint, PlatformSummary, Post


def _build_connectors() -> list:
    s = load_settings()
    platforms = s.get("platforms", {})
    all_connectors = [
        MetaConnector(platforms.get("meta", {})),
        YouTubeConnector(platforms.get("youtube", {})),
    ]
    # Only include platforms the user has explicitly enabled — the dashboard
    # should reflect real configured data, not mock fallbacks.
    return [c for c in all_connectors if c.enabled]


async def collect_posts(limit_per_platform: int = 25) -> list[Post]:
    posts: list[Post] = []
    for c in _build_connectors():
        posts.extend(await c.fetch_posts(limit=limit_per_platform))
    posts = annotate_sentiment(posts)
    posts.sort(key=lambda p: p.posted_at, reverse=True)
    return posts


async def build_dashboard() -> DashboardResponse:
    connectors = _build_connectors()
    posts: list[Post] = []
    summaries: list[PlatformSummary] = []

    for c in connectors:
        platform_posts = await c.fetch_posts(limit=25)
        platform_posts = annotate_sentiment(platform_posts)
        followers = await c.fetch_followers()
        posts.extend(platform_posts)
        likes = sum(p.likes for p in platform_posts)
        comments = sum(p.comments for p in platform_posts)
        shares = sum(p.shares for p in platform_posts)
        impressions = sum(p.impressions for p in platform_posts) or 1
        engagement = (likes + comments + shares) / impressions * 100
        # Synthetic delta for the prototype — production would diff against
        # the prior window stored in the database.
        rng = c._seeded_random(f"delta:{c.platform}")
        delta = round(rng.uniform(-12, 18), 1)
        summaries.append(
            PlatformSummary(
                platform=c.platform,
                followers=followers,
                posts_30d=len(platform_posts),
                engagement_rate=round(engagement, 2),
                delta_pct=delta,
            )
        )

    timeseries = _aggregate_daily(posts, days=14)
    top_posts = sorted(posts, key=lambda p: p.likes + p.comments + p.shares, reverse=True)[:6]
    all_posts = sorted(posts, key=lambda p: p.posted_at, reverse=True)

    # Persist a snapshot of current cumulative totals so day-over-day deltas
    # accumulate over time. Replaces the publish-date-only timeseries with one
    # that reflects engagement on existing posts as it actually happens.
    await record_snapshots(posts)
    snapshot_series = await compute_timeseries(days=14)
    if any(p.likes or p.comments or p.shares or p.impressions for p in snapshot_series):
        timeseries = snapshot_series

    return DashboardResponse(
        generated_at=datetime.now(timezone.utc),
        summaries=summaries,
        timeseries=timeseries,
        top_posts=top_posts,
        posts=all_posts,
    )


def _aggregate_daily(posts: list[Post], days: int) -> list[EngagementPoint]:
    today = datetime.now(timezone.utc).date()
    buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"likes": 0, "comments": 0, "shares": 0, "impressions": 0})
    for p in posts:
        d = p.posted_at.date().isoformat()
        buckets[d]["likes"] += p.likes
        buckets[d]["comments"] += p.comments
        buckets[d]["shares"] += p.shares
        buckets[d]["impressions"] += p.impressions

    out: list[EngagementPoint] = []
    for offset in range(days - 1, -1, -1):
        d = (today - timedelta(days=offset)).isoformat()
        b = buckets.get(d, {"likes": 0, "comments": 0, "shares": 0, "impressions": 0})
        out.append(EngagementPoint(date=d, **b))
    return out
