# DebugFlow Backend (MVP)

Production-style MVP backend for an AI-powered VS Code debugging assistant.

## Tech Stack
- Python 3.12
- FastAPI + Uvicorn
- Pydantic (v2) + pydantic-settings
- Gemini API via `google-generativeai`
- dotenv (`.env`)
- CORS enabled (VS Code extension friendly)

## Setup

### 1) Create and activate a virtual environment

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Configure environment variables

Copy/edit `backend/.env`:

```env
GEMINI_API_KEY=YOUR_KEY_HERE
GEMINI_MODEL=gemini-flash-latest
APP_NAME=DebugFlow
DEBUG=True
```

### 4) Run the server

```bash
cd backend
uvicorn app.main:app --reload
```

Open Swagger docs:
- http://127.0.0.1:8000/docs

## API

### Health Check

`GET /health`

### Analyze

`POST /api/analyze`

Request:
```json
{
  "error": "TypeError: Cannot read properties of undefined",
  "language": "javascript",
  "framework": "react",
  "code": "const data = user.items.map(...)"
}
```

Response:
```json
{
  "success": true,
  "data": {
    "summary": "...",
    "root_cause": "...",
    "severity": "medium",
    "explanation": "...",
    "suggested_fix": "...",
    "improved_code": "...",
    "best_practices": ["..."]
  }
}
```

## Gemini API Key

1. Create a key in Google AI Studio / Gemini API.
2. Put it in `backend/.env` as `GEMINI_API_KEY`.

Note: `google-generativeai` may emit deprecation warnings depending on your environment; this MVP follows the requested package, but you can later migrate the service layer to the newer Gemini SDK without changing the API contract.

## Notes (Future-ready structure)
- `app/core/security.py` contains a placeholder dependency for bearer auth.
- `app/core/config.py` includes basic knobs for rate limiting (middleware can be added later).
- Logging is centralized in `app/utils/logger.py`.
