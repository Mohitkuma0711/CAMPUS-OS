# CareerOS system architecture

## Runtime boundaries

- `client/` is the React/Vite application and owns navigation, UI state, and resume-builder interactions.
- `server/` is a small Express service exposing an API health endpoint.
- `ml-service/` is the Flask service for AI-assisted resume features and response caching.
- `job_scraper/` is the FastAPI Opportunities service. It owns Opportunities account auth, resume upload/parsing, public job discovery, and application tracking.

## Data behavior

The resume builder stores its working draft in browser local storage. Drafts are device- and browser-specific and do not sync with Opportunities accounts.

Supabase Auth owns Opportunities account creation, email confirmation, sign-in, and session refresh. The client sends Supabase access tokens to the FastAPI service, which validates them through Supabase Auth before creating/loading the matching profile. Supabase PostgreSQL stores profiles, resume text/file data, jobs, and application tracking when `SUPABASE_DB_URL` is configured. For local debug runs without that setting the API uses an ignored JSON file, and it fails startup if an explicitly configured database cannot connect.

Application tracking is dry-run only. The API records a pending application entry and does not submit forms, authenticate to job boards, or use browser automation. Public job listings are fetched only after a user starts a search. If `OPENAI_API_KEY` is configured, resume text and listing content may be sent to OpenAI for tailoring; otherwise matching uses local heuristics.

## Request flow

```text
React client
  -> Flask ML service for AI resume features
  -> SQLite response cache

React Opportunities page
  -> FastAPI Opportunities service
  -> Supabase PostgreSQL (or local debug JSON store)
  -> public job listing sources on user search
  -> optional OpenAI tailoring when configured
```

The Express service is currently independent of the resume workflow and provides `GET /api/health`.

## Configuration and secrets

Each runtime reads its own local environment file from `env/`. The Supabase URL and publishable key are public client configuration; the database connection string and OpenAI credentials belong only in the Opportunities API environment. Never embed Supabase secret/service-role keys or model provider credentials in the client bundle.
