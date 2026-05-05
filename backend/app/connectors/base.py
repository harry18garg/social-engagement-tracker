"""Connector interface.

Each platform connector implements `fetch_posts` and `fetch_followers`.
When credentials are missing or the platform is disabled, connectors return
deterministic mock data so the prototype is demoable without API keys.
"""

from __future__ import annotations

import hashlib
import random
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

from ..models import Platform, Post


class BaseConnector(ABC):
    platform: Platform = "meta_facebook"

    def __init__(self, settings: dict):
        self.settings = settings or {}

    @property
    def enabled(self) -> bool:
        return bool(self.settings.get("enabled"))

    @property
    def has_credentials(self) -> bool:
        return False

    @abstractmethod
    async def fetch_posts(self, limit: int = 20) -> list[Post]: ...

    @abstractmethod
    async def fetch_followers(self) -> int: ...

    def _seeded_random(self, key: str) -> random.Random:
        seed = int(hashlib.sha1(key.encode()).hexdigest(), 16) % (2**32)
        return random.Random(seed)

    def _mock_posts(self, limit: int, seed_key: str, samples: list[str]) -> list[Post]:
        rng = self._seeded_random(f"{self.platform}:{seed_key}")
        now = datetime.now(timezone.utc)
        posts: list[Post] = []
        for i in range(limit):
            text = rng.choice(samples)
            likes = rng.randint(20, 1500)
            comments = rng.randint(0, 250)
            shares = rng.randint(0, 180)
            impressions = likes * rng.randint(8, 25) + rng.randint(100, 500)
            posts.append(
                Post(
                    id=f"{self.platform}-{i}",
                    platform=self.platform,
                    author=seed_key or "Demo Brand",
                    posted_at=now - timedelta(days=i, hours=rng.randint(0, 12)),
                    text=text,
                    likes=likes,
                    comments=comments,
                    shares=shares,
                    impressions=impressions,
                    url=None,
                )
            )
        return posts
