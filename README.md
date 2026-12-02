# queryGuard

Operational analyst agent with guarded SQL, hybrid document search, and source citations.

## AI provider

Choose `openai`, `openrouter`, or `anthropic` in `LLM_PROVIDER`, then set `LLM_MODEL`, `LLM_API_KEY`, and `LLM_BASE_URL` in `.env` using `.env.example` as a template. OpenAI and OpenRouter use the same client; Anthropic uses its own client. Set the OpenRouter URL to `https://openrouter.ai/api/v1`. Restart the app after changing these values.

If you use document retrieval, the existing embedding integration still requires `OPENAI_API_KEY`; it is independent of the selected chat provider.
