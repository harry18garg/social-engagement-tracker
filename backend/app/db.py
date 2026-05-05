"""SQLite-backed snapshot store for engagement timeseries.

YouTube's free Data API only exposes cumulative totals (likeCount, viewCount,
commentCount). To produce a real 14-day trend, we periodically snapshot those
totals and compute day-over-day deltas per post.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import Column, DateTime, Index, Integer, String, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from .config import CONFIG_DIR
from .models import EngagementPoint, Post

CONFIG_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CONFIG_DIR / "snapshots.db"
ENGINE = create_async_engine(f"sqlite+aiosqlite:///{DB_PATH}", future=True)
Session = async_sessionmaker(ENGINE, expire_on_commit=False, class_=AsyncSession)
Base = declarative_base()


class PostSnapshot(Base):
    __tablename__ = "post_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(String, nullable=False, index=True)
    platform = Column(String, nullable=False)
    taken_at = Column(DateTime(timezone=True), nullable=False, index=True)
    likes = Column(Integer, nullable=False, default=0)
    comments = Column(Integer, nullable=False, default=0)
    shares = Column(Integer, nullable=False, default=0)
    impressions = Column(Integer, nullable=False, default=0)


Index("ix_post_snapshots_post_taken", PostSnapshot.post_id, PostSnapshot.taken_at)


async def init_db() -> None:
    async with ENGINE.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def record_snapshots(posts: list[Post]) -> None:
    """Insert one snapshot row per post with the current cumulative totals."""
    if not posts:
        return
    now = datetime.now(timezone.utc)
    async with Session() as session:
        for p in posts:
            session.add(
                PostSnapshot(
                    post_id=p.id,
                    platform=p.platform,
                    taken_at=now,
                    likes=p.likes,
                    comments=p.comments,
                    shares=p.shares,
                    impressions=p.impressions,
                )
            )
        await session.commit()


async def compute_timeseries(days: int = 14) -> list[EngagementPoint]:
    """Compute daily engagement deltas across all posts using stored snapshots.

    Strategy: for each post, take the last snapshot of each calendar day and
    diff against the previous day's last snapshot. Sum across posts per day.
    """
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    # Pull a small lookback window so the first day in range can diff against history.
    cutoff = datetime.combine(start - timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

    async with Session() as session:
        result = await session.execute(
            select(PostSnapshot).where(PostSnapshot.taken_at >= cutoff).order_by(PostSnapshot.taken_at)
        )
        rows = result.scalars().all()

    # Last snapshot of each day per post.
    last_per_day: dict[str, dict[date, PostSnapshot]] = defaultdict(dict)
    for r in rows:
        d = r.taken_at.astimezone(timezone.utc).date()
        last_per_day[r.post_id][d] = r

    daily: dict[date, dict[str, int]] = defaultdict(lambda: {"likes": 0, "comments": 0, "shares": 0, "impressions": 0})

    for post_id, by_day in last_per_day.items():
        sorted_days = sorted(by_day.keys())
        prev: PostSnapshot | None = None
        for d in sorted_days:
            cur = by_day[d]
            if prev is not None and start <= d <= today:
                daily[d]["likes"] += max(0, cur.likes - prev.likes)
                daily[d]["comments"] += max(0, cur.comments - prev.comments)
                daily[d]["shares"] += max(0, cur.shares - prev.shares)
                daily[d]["impressions"] += max(0, cur.impressions - prev.impressions)
            prev = cur

    out: list[EngagementPoint] = []
    for offset in range(days - 1, -1, -1):
        d = today - timedelta(days=offset)
        b = daily.get(d, {"likes": 0, "comments": 0, "shares": 0, "impressions": 0})
        out.append(EngagementPoint(date=d.isoformat(), **b))
    return out
