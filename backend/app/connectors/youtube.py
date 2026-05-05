"""YouTube Data API v3 connector.

Docs: https://developers.google.com/youtube/v3/docs
Free tier with daily quota; engagement metrics come from the videos.list and
channels.list endpoints.
"""

from __future__ import annotations

import httpx

from ..models import Post
from .base import BaseConnector

MOCK_VIDEOS = [
    "Product demo: end-to-end workflow walkthrough",
    "Customer interview: how we deployed in 4 weeks",
    "Tech talk — building reliable data pipelines",
    "Quarterly roadmap — what's shipping next",
    "How-to: setting up engagement tracking in 5 minutes",
    "Conference recap: top three takeaways",
]


class YouTubeConnector(BaseConnector):
    platform = "youtube"
    BASE = "https://www.googleapis.com/youtube/v3"

    @property
    def has_credentials(self) -> bool:
        return bool(self.settings.get("api_key") and self.settings.get("channel_id"))

    async def _resolve_channel_id(self, client: httpx.AsyncClient, api_key: str, raw: str) -> str | None:
        """Accept channel IDs (UCxxx), @handles, or legacy usernames and return a UC id."""
        raw = (raw or "").strip()
        if not raw:
            return None
        if raw.startswith("UC") and len(raw) >= 20:
            return raw
        params: dict[str, str] = {"key": api_key, "part": "id"}
        if raw.startswith("@"):
            params["forHandle"] = raw
        else:
            params["forUsername"] = raw
        r = await client.get(f"{self.BASE}/channels", params=params)
        r.raise_for_status()
        items = r.json().get("items", [])
        return items[0]["id"] if items else None

    async def fetch_posts(self, limit: int = 20) -> list[Post]:
        if not (self.enabled and self.has_credentials):
            return self._mock_posts(limit, self.settings.get("channel_id") or "demo-channel", MOCK_VIDEOS)

        api_key = self.settings["api_key"]
        async with httpx.AsyncClient(timeout=15.0) as client:
            channel_id = await self._resolve_channel_id(client, api_key, self.settings["channel_id"])
            if not channel_id:
                return []
            search = await client.get(
                f"{self.BASE}/search",
                params={
                    "key": api_key,
                    "channelId": channel_id,
                    "part": "id,snippet",
                    "order": "date",
                    "maxResults": limit,
                    "type": "video",
                },
            )
            search.raise_for_status()
            video_ids = [it["id"]["videoId"] for it in search.json().get("items", []) if it["id"].get("videoId")]
            if not video_ids:
                return []
            stats = await client.get(
                f"{self.BASE}/videos",
                params={
                    "key": api_key,
                    "id": ",".join(video_ids),
                    "part": "snippet,statistics",
                },
            )
            stats.raise_for_status()
        posts: list[Post] = []
        for item in stats.json().get("items", []):
            s = item.get("statistics", {})
            sn = item.get("snippet", {})
            posts.append(
                Post(
                    id=item["id"],
                    platform="youtube",
                    author=sn.get("channelTitle", ""),
                    posted_at=sn.get("publishedAt"),
                    text=sn.get("title", ""),
                    likes=int(s.get("likeCount", 0)),
                    comments=int(s.get("commentCount", 0)),
                    shares=0,
                    impressions=int(s.get("viewCount", 0)),
                    url=f"https://www.youtube.com/watch?v={item['id']}",
                )
            )
        return posts

    async def fetch_followers(self) -> int:
        if not (self.enabled and self.has_credentials):
            rng = self._seeded_random(f"followers:{self.settings.get('channel_id') or 'demo'}")
            return rng.randint(2000, 25000)
        api_key = self.settings["api_key"]
        async with httpx.AsyncClient(timeout=15.0) as client:
            channel_id = await self._resolve_channel_id(client, api_key, self.settings["channel_id"])
            if not channel_id:
                return 0
            r = await client.get(
                f"{self.BASE}/channels",
                params={"key": api_key, "id": channel_id, "part": "statistics"},
            )
            r.raise_for_status()
            items = r.json().get("items", [])
            if not items:
                return 0
            return int(items[0]["statistics"].get("subscriberCount", 0))
