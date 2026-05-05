# Social Media Engagement Tracker

A reference implementation for an AI-powered social media engagement tracker
with a configurable dashboard, settings page, and conversational insights.
Designed as a starter for customer engagements — fork it, point it at real
APIs, and extend.

## What's in the box

- **FastAPI backend** with a pluggable connector pattern (Meta, YouTube
  shipped; LinkedIn and X scaffolded). Each connector falls back to mock
  data when credentials aren't configured, so the UI runs end-to-end with
  zero setup.
- **Dashboard** (`/`) — KPI cards per platform, 14-day engagement trend,
  channel mix, top performing posts.
- **AI Insights** (`/insights`) — auto-generated narrative summary,
  recommended actions, and a conversational Q&A panel.
- **Settings** (`/settings`) — configure platform handles, API keys, and
  the AI provider (mock / OpenAI / Azure OpenAI). Secrets are masked.
- **AI module** with sentiment classification, narrative insights, and
  retrieval-grounded Q&A. Default provider is built-in heuristics; swap
  to OpenAI or Azure OpenAI by setting the provider on the Settings page.

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Then open <http://localhost:8000>. The first load uses mock data — visit
**Settings** to plug in real API keys.

## Project layout

```
social-engagement-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py              FastAPI app + static frontend mount
│   │   ├── aggregator.py        Combines connector output for the dashboard
│   │   ├── ai.py                Sentiment, insights, Q&A
│   │   ├── config.py            JSON-backed settings store
│   │   ├── models.py            Pydantic schemas
│   │   └── connectors/          Meta, YouTube (others scaffolded)
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── index.html               Dashboard
│   ├── settings.html            Configure platforms + AI
│   ├── insights.html            AI insights + chat
│   └── *.js, styles.css
└── README.md
```

## Wiring up real APIs

| Platform | Where to start | Required scopes / tier |
|----------|----------------|------------------------|
| Meta (FB + IG) | Meta Business Suite → create an app | `pages_read_engagement`, `pages_show_list`, `instagram_basic`, `instagram_manage_insights` |
| YouTube | Google Cloud Console → enable YouTube Data API v3 | API key (free quota) |
| LinkedIn | LinkedIn Developer Portal — Marketing API | LinkedIn Partner program approval |
| X (Twitter) | developer.x.com → create a project | Basic ($) or Pro ($$$) tier for engagement metrics |

Add credentials in **Settings**. Existing tokens are masked when re-loaded;
leave the field blank to keep the saved value.

## Replacing the mock AI

The `mock` provider uses lexicon-based sentiment and templated narrative
generation. To swap in a real LLM:

1. Set `ai.provider` to `openai` or `azure_openai` in **Settings**.
2. Provide an API key.
3. Extend `app/ai.py` — point `generate_insights` and `answer_question`
   at the SDK of your choice. The retrieval payload (the list of `Post`
   objects) is already collected by the aggregator — pass it as context.

## Production hardening (next steps)

- Replace the JSON settings store with Postgres + a secrets manager.
- Add OAuth login for the dashboard (Azure AD recommended for enterprise).
- Persist post snapshots to enable real week-over-week deltas.
- Add background scheduler (Celery / APScheduler) for periodic refreshes.
- Containerize with Docker; deploy to Azure App Service or AWS ECS.
- Wire up Application Insights / OpenTelemetry for observability.
