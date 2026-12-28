# Local AI upgrade

Set MODEL_MODE=ollama and OLLAMA_MODEL=qwen3:8b in .env. Run bash start.sh.
The startup check verifies the installed model and tests a structured result through Microsoft Agent Framework.
Agent Framework uses OpenAIChatCompletionClient with the local OpenAI-compatible Ollama endpoint on 127.0.0.1:11434 (no paid API key). The HTTP client ignores proxy variables; there is no cloud fallback.
Local prompt screening, framework extraction, evidence assessment and a separate findings validator call the model sequentially. The validator can remove existing evidence citations, never create or change them. Exact-citation validation and deterministic metadata/conflict checks remain. Human Reviewer approval is required.
Existing database, uploads, packages and previous assessment records are untouched by the upgrade.
Local 8B model outputs may vary and can be slow. Use synthetic data only; large input documents may need splitting. New assessment data is labeled ollama; offline and OpenAI modes remain available. Run a small scoped assessment before a full 20-control assessment.
Automated verification: regression suite (13 tests), actual SDK using mocked HTTP response (loopback URL and JSON schema), validator acceptance/rejection test (15 total), TypeScript and Vite build. Real Qwen inference not tested here; the startup probe on your Mac checks it.
