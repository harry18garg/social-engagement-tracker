"""AI services: sentiment, narrative insights, and conversational Q&A.

The default provider is `mock`, which uses lightweight heuristics so the
prototype runs without external API access. To enable real AI:

  1. Set `ai.provider` to `openai` (or `azure_openai`) in the Settings page.
  2. Provide an API key.
  3. Restart or trigger a refresh — calls will route to the live model.
"""

from __future__ import annotations

import statistics
from typing import Iterable

from .models import InsightResponse, Post

POSITIVE_WORDS = {
    "love", "great", "amazing", "excellent", "fantastic", "awesome",
    "thanks", "thank", "happy", "excited", "best", "wonderful", "🎉",
}
NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "worst", "hate", "broken", "issue",
    "problem", "disappointed", "slow", "buggy", "frustrating",
}


def classify_sentiment(text: str) -> str:
    if not text:
        return "neutral"
    lowered = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in lowered)
    neg = sum(1 for w in NEGATIVE_WORDS if w in lowered)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "negative"
    return "neutral"


def annotate_sentiment(posts: Iterable[Post]) -> list[Post]:
    out: list[Post] = []
    for p in posts:
        out.append(p.model_copy(update={"sentiment": classify_sentiment(p.text)}))
    return out


def generate_insights(posts: list[Post]) -> InsightResponse:
    if not posts:
        return InsightResponse(
            headline="No data yet",
            bullets=["Connect at least one platform on the Settings page to begin."],
            recommended_actions=["Open Settings and add your first social handle."],
        )

    total_engagement = sum(p.likes + p.comments + p.shares for p in posts)
    avg_engagement = total_engagement / len(posts)
    impressions = sum(p.impressions for p in posts) or 1
    er = total_engagement / impressions * 100

    by_platform: dict[str, list[Post]] = {}
    for p in posts:
        by_platform.setdefault(p.platform, []).append(p)

    leader = max(
        by_platform.items(),
        key=lambda kv: sum(p.likes + p.comments + p.shares for p in kv[1]),
    )[0]

    top = max(posts, key=lambda p: p.likes + p.comments + p.shares)
    sentiment_counts = {"positive": 0, "neutral": 0, "negative": 0}
    for p in posts:
        sentiment_counts[p.sentiment or classify_sentiment(p.text)] += 1
    pos_share = sentiment_counts["positive"] / len(posts) * 100

    likes = [p.likes for p in posts]
    median_likes = statistics.median(likes)

    bullets = [
        f"Engagement rate across all platforms is {er:.1f}% ({total_engagement:,} interactions on {impressions:,} impressions).",
        f"{leader.replace('_', ' ').title()} is your strongest channel by total interactions this period.",
        f"Median post earns {median_likes:.0f} likes; the top post earned {top.likes:,} likes and {top.comments:,} comments.",
        f"Audience sentiment is {pos_share:.0f}% positive across the sampled posts.",
    ]
    actions = [
        f"Double down on {leader.replace('_', ' ').title()} — schedule one extra post next week.",
        "Reply to high-engagement comments within 24 hours to compound reach.",
    ]
    if sentiment_counts["negative"] >= max(2, len(posts) // 10):
        actions.append("Triage negative comments — flag recurring themes for the support team.")
    if avg_engagement < median_likes * 0.5:
        actions.append("Several posts are underperforming the median — review formats and posting times.")

    return InsightResponse(
        headline=f"Strong week on {leader.replace('_', ' ').title()} — {er:.1f}% engagement rate.",
        bullets=bullets,
        recommended_actions=actions,
    )


def answer_question(question: str, posts: list[Post]) -> tuple[str, list[str]]:
    """Heuristic Q&A grounded in the loaded posts. Real deployments would
    swap this for a retrieval-augmented LLM call.
    """
    q = question.lower().strip()
    if not posts:
        return "I don't have any social data yet. Connect a platform on the Settings page.", []

    if any(k in q for k in ("top", "best", "highest")):
        top = max(posts, key=lambda p: p.likes + p.comments + p.shares)
        return (
            f"Your top post is on {top.platform.replace('_', ' ').title()}: "
            f"\"{top.text[:120]}\" with {top.likes:,} likes and {top.comments:,} comments.",
            [top.id],
        )
    if "negative" in q or "complaint" in q:
        negs = [p for p in posts if (p.sentiment or classify_sentiment(p.text)) == "negative"]
        if not negs:
            return "No clearly negative posts in the current window.", []
        sample = negs[:3]
        return (
            f"I found {len(negs)} posts trending negative. Examples: "
            + " | ".join(f"\"{p.text[:60]}\"" for p in sample),
            [p.id for p in sample],
        )
    if "instagram" in q or "ig" in q:
        items = [p for p in posts if p.platform == "meta_instagram"]
    elif "facebook" in q or "fb" in q:
        items = [p for p in posts if p.platform == "meta_facebook"]
    elif "youtube" in q or "video" in q:
        items = [p for p in posts if p.platform == "youtube"]
    else:
        items = posts
    if not items:
        return "No posts found for that platform in the current window.", []
    likes = sum(p.likes for p in items)
    comments = sum(p.comments for p in items)
    return (
        f"Across {len(items)} posts in scope: {likes:,} total likes, {comments:,} comments, "
        f"and an average of {likes // max(1, len(items))} likes per post.",
        [p.id for p in items[:5]],
    )
