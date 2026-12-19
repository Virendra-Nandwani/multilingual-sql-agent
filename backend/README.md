# RetailPulse BI — Multilingual SQL Agent FastAPI Backend

Production-structured FastAPI backend migrating the existing Streamlit Multilingual (English / Hinglish / Hindi) Self-Correcting SQL Data Analyst into REST APIs for a React + TypeScript frontend.

The original Streamlit application (`app.py`), `src/`, `data/`, `eval/`, `notebooks/`, and `tests/` remain completely intact as working references.

## Architecture

```text
backend/
├── app/
│   ├── main.py                      # FastAPI application factory & CORS/error setup
│   ├── api/
│   │   ├── dependencies.py          # Dependency injection (settings, DB manager, LLM client)
│   │   └── routes/
│   │       ├── health.py            # GET  /api/health
│   │       ├── schema.py            # GET  /api/schema
│   │       ├── query.py             # POST /api/query
│   │       ├── upload.py            # POST /api/upload, POST /api/upload/reset
│   │       └── dashboard.py         # GET  /api/dashboard/summary
│   ├── core/
│   │   ├── config.py                # Pydantic Settings + python-dotenv
│   │   ├── exceptions.py            # Domain exceptions & safe JSON error handlers
│   │   └── sql_guard.py             # Read-only SQL validator & safe executor
│   ├── agents/
│   │   └── sql_agent.py             # Multilingual self-correcting Text-to-SQL loop
│   ├── services/
│   │   ├── llm_client.py            # Groq REST client (requests) with model discovery
│   │   ├── schema_service.py        # Schema inspection & structured metadata
│   │   ├── dashboard_service.py     # Retail & generic dataset KPI summaries
│   │   ├── chart_service.py         # Plotly builders + chart recommendation metadata
│   │   └── upload_service.py        # CSV/Excel validation, period detection & consolidation
│   ├── database/
│   │   └── connection.py            # Read-only SQLite URIs, timeout guard, active DB manager
│   ├── schemas/
│   │   ├── query.py                 # QueryRequest schema
│   │   ├── response.py              # Health, Schema, Query, Dashboard response schemas
│   │   └── upload.py                # Upload & Reset response schemas
│   └── utils/
│       └── language.py              # Hindi/Hinglish/English detection & glossary
├── tests/
│   ├── conftest.py                  # Temp SQLite fixtures & mock LLM helpers
│   ├── test_api.py                  # Endpoint, multilingual, upload & response tests
│   └── test_sql_safety.py           # Read-only SQL guard, timeout & agent retry tests
├── requirements.txt
└── .env.example
```

## Installation

From the repository root (`multilingual-sql-agent/`):

```bash
pip install -r backend/requirements.txt
```

## Environment Setup

Copy `backend/.env.example` to `backend/.env` and configure values:

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=
DATABASE_PATH=../data/retail_india.db
```

### Groq API Configuration

- The backend reuses the existing lightweight `requests`-based Groq OpenAI-compatible client (`https://api.groq.com/openai/v1/chat/completions`), so the separate `groq` SDK package is **not** required.
- Leave `GROQ_MODEL` blank to auto-select the highest-priority chat-capable model accessible to your API key (`openai/gpt-oss-120b`, `llama-3.3-70b-versatile`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `llama-3.1-8b-instant`).
- `GROQ_API_KEY` is never exposed in API responses, Swagger schemas, or error messages.

## Starting FastAPI

From the repository root (`multilingual-sql-agent/`):

```bash
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

- API base URL: `http://localhost:8000`
- Interactive Swagger docs: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Backend status, SQLite connectivity, active dataset type, table count, and whether Groq is configured (never exposes the key). |
| `GET` | `/api/schema` | Tables, row counts, columns, primary/foreign keys, low-cardinality categorical values, sample rows, date ranges, and cross-lingual glossary. |
| `POST` | `/api/query` | Translates English/Hinglish/Hindi questions into validated read-only SQL with self-correction, execution telemetry, retry traces, and chart recommendation metadata. |
| `POST` | `/api/upload` | Uploads 1–12 `.csv`, `.xlsx`, or `.xlsm` files into an isolated UUID-named SQLite database (never overwrites the default retail DB). |
| `POST` | `/api/upload/reset` | Switches the active database back to the default sample database. |
| `GET` | `/api/dashboard/summary` | Returns KPIs and breakdowns for the active dataset (Retail India star schema or uploaded CSV/Excel / multi-period schema). |

### Example `POST /api/query` Request

```json
{
  "question": "Show total sales by city",
  "language": "auto"
}
```

Supported `language` values: `"auto"`, `"English"`, `"Hinglish"`, `"Hindi"`.

## Running Tests

Tests run completely offline using temporary SQLite databases and mocked LLM responses (no Groq API key required):

```bash
pytest backend/tests -v
```

You can also still run the original Streamlit tests:

```bash
pytest tests -v
```

## Security Controls

- All analytical SQL queries run through `validate_readonly_sql` (single `SELECT`/`WITH` statement only, forbidden DML/DDL/PRAGMA/ATTACH keywords blocked, row limit enforced).
- SQLite connections for queries, schema inspection, and dashboard summaries use read-only URI mode (`?mode=ro`), `PRAGMA query_only = ON`, and a `set_progress_handler` execution timeout.
- Uploaded filenames are stripped of directory traversal components, validated against extension allowlist (`.csv`, `.xlsx`, `.xlsm`) and file size caps, and written strictly to an isolated temp directory with UUID filenames.
- Global exception handlers return structured JSON errors without exposing stack traces or secrets.
