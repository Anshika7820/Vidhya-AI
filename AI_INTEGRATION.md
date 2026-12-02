# AI Integration & Health Architecture (`AI_INTEGRATION.md`)

**Candidate:** Anshika (Registration No: `12317053`)

---

## Server-Side Multi-Provider Design

- Configuration is read exclusively server-side via `backend/app/config.py` (`LLM_PROVIDER`, `LLM_MODEL`, and provider-specific API keys in `backend/.env`).
- Supported adapters in `backend/app/generation/question_generator.py`: Google Gemini (`google-genai`), OpenAI (`openai`), Groq (`groq`), and Anthropic (`anthropic`), with timeouts (`AI_TIMEOUT_SECONDS=45`) and structured JSON extraction.
- **Zero Disclosure Guarantee:** Provider names, model names, system prompts, and keys never appear in API responses, error messages, PDF metadata, or frontend bundles.

---

## Explicit Separation of Live vs. Mock Modes

| Mode / State | Condition | Reported `connection_status` | Behavior |
|---|---|---|---|
| **Unconfigured** | Matching API key empty & `AI_MOCK_MODE=false` | `NOT CONFIGURED` | Generation fails safely with HTTP `503` generic message; Admin AI Connectivity displays `NOT CONFIGURED`. |
| **Explicit Mock Mode (CI / Testing)** | `AI_MOCK_MODE=true` | `NOT CONFIGURED (Mock Mode Active)` | Deterministic NCERT-passage-grounded generator runs for API/Playwright CI tests; every `RagTraceModel` and `AiHealthEventModel` record is explicitly tagged `mode = "mock"`. |
| **Live AI Service** | Valid API key configured in `backend/.env` | `CONNECTED` / `ERROR` / `CONFIGURED (Unverified)` | `POST /api/admin/ai-health/check` executes a minimal JSON round-trip test, validates schema parsing, and records latency and success rate without leaking provider identity. |

---

## Observed Connectivity State in This Build

- `backend/.env` does not currently contain a live `GEMINI_API_KEY` (`ai_configured: false`).
- `get_ai_health_summary()` accurately reports `connection_status: "NOT CONFIGURED"` rather than fabricating a connected state.
- Once `GEMINI_API_KEY` is added to `backend/.env`, clicking **Test Live Connectivity** in **Admin → AI & RAG Monitoring → AI Connectivity** verifies real JSON generation and updates live latency/success metrics.
