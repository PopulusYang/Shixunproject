# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Flask web app ("教师作业批改助手") that uses Baidu's 灵境矩阵智能体平台 and ERNIE LLM to grade student homework across 9 subjects (语文/数学/英语/物理/化学/生物/历史/地理/政治). The AI returns structured JSON, which the frontend renders into visual grading cards with score tables, layered comments, and correction suggestions.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app (starts on http://localhost:5000)
python app.py

# Run all prompt/JSON output tests (requires valid api.json credentials)
python tests/test_prompts.py

# Test a single subject
python tests/test_prompts.py chinese
python tests/test_prompts.py math
# Available: chinese, math, english, physics, chemistry, biology, history, geography, politics, irrelevant

# Run UI tests (requires app running on localhost:5000 + Playwright installed)
python tests/test_ui.py
```

## Architecture

### Backend (Python/Flask)

- **`app.py`** — Routes and SSE streaming. The `/api/chat` endpoint dispatches to either the agent or ERNIE direct path based on the `model` field. SSE responses are wrapped as `data: {json}\n\n` with a `[DONE]` terminator.
- **`config.py`** — Loads credentials from `api.json` at import time. Defines `SUBJECTS`, `MODELS`, and `ERNIE_SYSTEM_PROMPTS` (the JSON-output prompts used by ERNIE direct mode).
- **`baidu_service.py`** — API service layer. Two streaming generators:
  - `stream_agent_chat()` — calls the 灵境矩阵 Agent Conversation API (SSE). In agent mode, subject detection is handled by the Baidu workflow, not by injecting a subject prefix (unless `auto_detect=false`).
  - `stream_ernie_chat()` — calls ERNIE models directly with subject-specific system prompts from `ERNIE_SYSTEM_PROMPTS`.
  - Also handles OAuth token caching (`get_access_token()`) and file text extraction (`.txt`/`.docx`/`.pdf`).

### Frontend (vanilla JS + Tailwind CDN)

- **`templates/index.html`** — Single-page layout with sidebar (subject selector, model dropdown, auto-detect toggle) and chat area. Loads Tailwind, marked.js (pinned v4.3.0), and KaTeX from CDN.
- **`static/js/app.js`** — Core frontend logic:
  - **SSE consumption**: Reads the stream, detects JSON mode when `fullText` starts with `{` or ` ```json `, then shows a processing animation instead of live-typing the raw JSON.
  - **JSON extraction** (`extractJSON`): Three strategies — ` ```json ``` ` block, bare ` ``` ``` ` block, bracket-matched `{...}`. Falls back to `fixLLMJson()` which is a state-machine that escapes control characters inside JSON string values (LLMs frequently emit unescaped newlines in long text fields like `display`).
  - **Structured rendering** (`renderCorrection`): Converts parsed JSON into visual grading cards — score boxes, dimension progress bars, per-question CoT analysis, error annotations, three-layer comments (knowledge/ability/literacy), highlights, improvements, sample essays. Handles field name variants from different subject templates (e.g., `dim.max` vs `dim.fullScore`, `comments.knowledge` vs `comments["知识层"]`).
  - **Error responses**: `{"error": true, "message": "..."}` from the agent (e.g., non-homework input) renders as a styled warning card via `renderErrorMessage()`.
  - **Auto-detect toggle**: When model is `"agent"`, auto-detect is forced on and subject buttons are disabled. For ERNIE direct models, the user can toggle manually.
- **`static/css/style.css`** — Custom styles for JSON processing animation, structured result cards (`.rc-*` classes), error notices, Markdown prose, and KaTeX overrides.

### Key Design Decisions

- **JSON from LLM is unreliable**: The `fixLLMJson` state-machine and bracket-matching extraction exist because ERNIE frequently outputs JSON with unescaped newlines/tabs inside string values. Always test JSON parsing changes against real API output.
- **Agent vs ERNIE direct**: Agent mode uses Baidu's workflow (which includes its own subject detection and prompt logic). ERNIE direct mode uses the system prompts defined in `config.py`'s `ERNIE_SYSTEM_PROMPTS`. The two paths produce different JSON shapes — the frontend `renderCorrection` handles both.
- **`api.json` is gitignored** — it contains the agent ID and secret key. The app will fail to start without it.

## Testing Notes

- `test_prompts.py` calls the real ERNIE API (not mocked). It validates JSON structure, required fields, and subject-specific fields for all 9 subjects plus an irrelevant-content test. There's a 3-second delay between tests to avoid rate limiting.
- `test_ui.py` uses Playwright (headless Chromium) to verify the UI loads correctly — checks title, subject buttons, model dropdown, welcome message, input area, and takes screenshots to `docs/screenshots/`.
- During gaokao periods (June), the Baidu API's sensitive word filter (error 1113) may block content that would otherwise be fine. Use elementary-school-level test inputs as a workaround.
