# CareerOS

A full-stack career development platform.

## Project Structure

- `client/`: React frontend (Vite)
- `server/`: Node.js Express health endpoint
- `ml-service/`: Flask service (AI/ML endpoints)
- `job_scraper/`: FastAPI Opportunities API with Supabase PostgreSQL support
- `env/`: centralized local environment files and service-specific templates

## Setup Instructions

## Local setup

1. Copy the relevant templates in `env/` to their active service filenames. See [`env/README.md`](env/README.md).
2. Start the API: `cd server && npm install && npm run dev` (port `5000`).
3. Start the ML service: `cd ml-service && .venv/bin/python app.py` (port `5001`).
4. Create an Opportunities API environment with `python3 -m venv job_scraper/.venv && job_scraper/.venv/bin/pip install -r job_scraper/requirements.txt`, then start it from the project root with `job_scraper/.venv/bin/uvicorn backend.main:app --app-dir job_scraper --reload --port 8000`.
5. Start the client: `cd client && npm install && npm run dev` (Vite port `5173`).

The Opportunities page provides Supabase Auth sign-in, PDF resume upload, public job discovery, resume-based matching, and an application tracker. Set the Supabase URL and publishable key in `env/.env` and `env/job-scraper.env`, and configure Supabase Auth's site URL and redirect allowlist for `http://localhost:5173`. Configure `SUPABASE_DB_URL` in `env/job-scraper.env` for persistent profile and job data; in local debug mode without it, the API uses an ignored JSON file for development. Application tracking is dry-run only: it never submits applications or logs in to job sites.

Health checks:

- API: `GET http://localhost:5000/api/health`
- ML service: `GET http://localhost:5001/health`
- Opportunities API: `GET http://localhost:8000/health`

The resume builder is available at `http://localhost:5173/resume`. Its drafts remain local to the current browser and are not synced to the Opportunities account.

## Engineering handoff

- [System architecture](docs/ARCHITECTURE.md) — runtime boundaries, request flow, data ownership, auth, environments, and failure isolation.
- [LLM architecture](docs/LLM_ARCHITECTURE.md) — Gemini API routing and task failure contracts.
- [Conventions](docs/CONVENTIONS.md) — naming, commits, branches, and dependency boundaries.
- `env/` — per-service environment templates.
