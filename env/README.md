# Environment configuration

Keep local secrets in this folder only. They are not committed to source control.

| Service | Active file | Template |
| --- | --- | --- |
| Vite client | `env/.env` | `frontend.env.example` |
| Express API | `env/server.env` | `server.env.example` |
| Flask ML service | `env/ml-service.env` | `ml-service.env.example` |
| Opportunities API | `env/job-scraper.env` | `job-scraper.env.example` |

Copy `frontend.env.example` to `env/.env` for Vite; the other templates should be copied to the active paths in the table before starting their services. Never expose server-only values such as `GEMINI_API_KEY` in the Vite environment file.

For Supabase Auth, set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` in `env/.env`, and set matching `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in `env/job-scraper.env`. The publishable key is intended for browser use; never put the Supabase secret/service-role key in the client. Configure the Supabase Auth site URL and redirect allowlist to include `http://localhost:5173`.

Set `SUPABASE_DB_URL` in the API environment for persistent Opportunities profiles, resumes, jobs, and applications. With no database URL, `APP_DEBUG=true` enables a local JSON development database at `env/job-scraper.localdb.json`; this file can contain account and resume data, is ignored by Git, and is not a production substitute. Keep it private. If a configured Supabase connection fails, the API exits with an error instead of silently switching databases.

`OPENAI_API_KEY` is optional; when configured, resume text and public job listing content may be sent to OpenAI for job tailoring.
