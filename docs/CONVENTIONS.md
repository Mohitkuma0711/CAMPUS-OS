# CareerOS engineering conventions

## File and folder naming

- Use `kebab-case` for new files and folders: `resume-detail.jsx`, `resume-builder/`.
- Use `PascalCase` for React components and component files when the file exports one component: `HeroPage.jsx`, `ResumeBuilder.jsx`.
- Use `camelCase` for JavaScript functions and variables; use `SCREAMING_SNAKE_CASE` only for true constants.
- Keep feature code colocated under the feature domain instead of creating new global type folders.

## Commits

Use Conventional Commits:

```text
<type>(<scope>): <imperative summary>
```

Examples:

- `feat(resume): save conversational drafts locally`
- `fix(resume): preserve local drafts after reload`
- `docs(architecture): define ML failure isolation`
- `chore(infra): add staging environment template`

Keep the subject under  imperative and concise; explain migration or behavior risk in the body when needed.

## Branches

Use short lowercase names with a type prefix:

- `feature/resume-forking`
- `fix/resume-draft-recovery`
- `docs/system-architecture`
- `chore/upgrade-ollama-client`

Branches should describe one outcome and should not include credentials, ticket secrets, or personal names.

## Boundaries

- React persists resume drafts in browser local storage and calls the ML service for AI features.
- `job_scraper` owns Opportunities accounts, uploaded resumes, job discovery, and dry-run application tracking; it never submits applications.
- Keep API and ML-service boundaries explicit; do not expose server-only credentials in the client.
- Keep the Supabase database connection string and optional OpenAI credentials in the Opportunities API environment only; the public Supabase publishable key may be present in Vite config but never use a secret/service-role key there.
- `ml-service` owns prompts, LLM routing, validation, cache, and AI error semantics.
- Never log API keys or full resume/interview content in production logs.
