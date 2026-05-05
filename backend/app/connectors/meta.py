"""Meta (Facebook + Instagram) connector.

Real API: https://developers.facebook.com/docs/graph-api
Required scopes: pages_read_engagement, pages_show_list, instagram_basic,
instagram_manage_insights.

The prototype falls back to deterministic mock data when no access token is
configured so the UI is demoable end-to-end.
"""

from __future__ import annotations

import httpx

from ..models import Post
from .base import BaseConnector

MOCK_POSTS_FB = [
    "Excited to announce our new partnership program 🎉",
    "Behind the scenes from yesterday's customer roundtable.",
    "Thank you to everyone who joined the launch event!",
    "Fresh from the design team — what do you think?",
    "We're hiring! Check the link in our bio.",
    "Customer story: how one team cut reporting time by 60%.",
    "Three lessons from our latest deployment.",
    "Thinking about what's next for the industry.",
]


class MetaConnector(BaseConnector):
    platform = "meta_facebook"
    GRAPH_BASE = "https://graph.facebook.com/v20.0"

    @property
    def has_credentials(self) -> bool:
        return bool(self.settings.get("access_token") and self.settings.get("page_id"))

    async def fetch_posts(self, limit: int = 20) -> list[Post]:
        if not (self.enabled and self.has_credentials):
            return self._mock_posts(limit, self.settings.get("page_id") or "demo-page", MOCK_POSTS_FB)

        token = self.settings["access_token"]
        page_id = self.settings["page_id"]
        url = f"{self.GRAPH_BASE}/{page_id}/posts"
        params = {
            "fields": "id,message,created_time,permalink_url,reactions.summary(true),comments.summary(true),shares,insights.metric(post_impressions)",
            "limit": limit,
            "access_token": token,
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            payload = r.json()

        posts: list[Post] = []
        for item in payload.get("data", []):
            impressions = 0
            for ins in item.get("insights", {}).get("data", []):
                if ins.get("name") == "post_impressions":
                    impressions = ins.get("values", [{}])[0].get("value", 0)
            posts.append(
                Post(
                    id=item["id"],
                    platform="meta_facebook",
                    author=page_id,
                    posted_at=item["created_time"],
                    text=item.get("message", ""),
                    likes=item.get("reactions", {}).get("summary", {}).get("total_count", 0),
                    comments=item.get("comments", {}).get("summary", {}).get("total_count", 0),
                    shares=(item.get("shares") or {}).get("count", 0),
                    impressions=impressions,
                    url=item.get("permalink_url"),
                )
            )
        return posts

    async def fetch_followers(self) -> int:
        if not (self.enabled and self.has_credentials):
            rng = self._seeded_random(f"followers:{self.settings.get('page_id') or 'demo'}")
            return rng.randint(8000, 45000)

        token = self.settings["access_token"]
        page_id = self.settings["page_id"]
        url = f"{self.GRAPH_BASE}/{page_id}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url, params={"fields": "fan_count", "access_token": token})
            r.raise_for_status()
            return int(r.json().get("fan_count", 0))
