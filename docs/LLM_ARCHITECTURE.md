# CareerOS LLM architecture

## Stable interface

All AI tasks call the same Flask-side function:

```python
from llm_client import generate

result = generate(prompt, response_format="json", model=None)
```

Task code does not know which provider served the response. The default provider is **Gemini** (`gemini-2.0-flash`). Set `GEMINI_API_KEY` in the ML service environment. The key is server-side only and must never be placed in the React `VITE_*` environment.

## Routing

1. `LLM_PROVIDER=gemini` (default) routes all tasks to the Gemini API.
2. `LLM_PROVIDER=local` routes to Ollama at `OLLAMA_HOST` (legacy).
3. `LLM_PROVIDER=api` routes to an OpenAI-compatible API adapter (legacy).
4. JSON responses receive validation before returning to a route.
5. Every request has a bounded timeout; no request is allowed to hold a core API worker indefinitely.

## Task ownership

- Resume feedback: structured JSON through Gemini.
- ATS reports: structured JSON through Gemini.
- Test generation: structured JSON through Gemini.
- Mock interview feedback: Gemini (previously API provider).
- Improve resume: structured JSON through Gemini.

## Failure contract

The ML service returns typed failures and the Node service translates them to user-visible states such as `feedback_delayed` or `ai_unavailable`. Resume persistence and dashboard reads do not depend on an LLM response. Prompts and task response schemas are versioned alongside the task route so model changes can be evaluated before rollout.

## Local operations

```bash
cd Backend/ml-service
.venv/bin/python app.py
```

Ensure `GEMINI_API_KEY` is set in `env/ml-service.env` before starting the service.
