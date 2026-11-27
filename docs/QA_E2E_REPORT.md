# CareerOS E2E verification

## Current results

- Client production build: passed. Vite reports the existing large-chunk advisory.
- Client lint: passed with warnings in existing files.
- Client E2E: 29 tests passed, including Opportunities navigation/dry-run tracking and resume-builder behavior.
- Express server syntax check: passed.
- Opportunities API auth tests: Supabase profile bootstrap, rejected-token handling, and auth-service failure handling passed with mocked Supabase responses.

## Data behavior

Resume drafts are saved in the current browser's local storage and do not sync with Opportunities accounts. The Opportunities feature uses Supabase Auth and Supabase PostgreSQL when configured. Its local debug fallback stores profile and job data in an ignored JSON file.

Opportunities application tracking is dry-run only; no external application is submitted. Local sign-in requires Supabase URL/anon-key configuration; Supabase PostgreSQL is needed for persistent profile and job data. The client E2E suite mocks Supabase and the API and does not require real credentials.
