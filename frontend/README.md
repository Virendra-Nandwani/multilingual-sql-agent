# RetailPulse BI — React + TypeScript Frontend

Production-quality Business Intelligence and Analytics frontend for the **Multilingual Self-Correcting SQL Data Analyst**, built around the existing FastAPI backend.

## Technology Stack

- **React 18** + **TypeScript** + **Vite**
- **Tailwind CSS** (enterprise light-theme design system)
- **React Router DOM** (7 application routes)
- **TanStack Query** (server state & automatic cache invalidation)
- **Axios** (centralized API client with typed error extraction)
- **Recharts** (interactive responsive visualizations)
- **React Hook Form + Zod** (validated query composer)
- **Lucide React** (consistent iconography)

## Project Structure

```text
frontend/
├── src/
│   ├── api/client.ts                  # Axios instance & error normalization
│   ├── services/apiService.ts         # Typed REST calls for all FastAPI endpoints
│   ├── hooks/useApi.ts                # TanStack Query hooks & mutations
│   ├── context/AppContext.tsx         # UI preferences, session query log & toasts
│   ├── types/api.ts                   # Exact mirrors of FastAPI Pydantic schemas
│   ├── utils/                         # Formatters, CSV export, SQL tokenizer
│   ├── components/
│   │   ├── layout/                    # Sidebar, Topbar, AppShell
│   │   ├── dashboard/                 # KpiCard
│   │   ├── charts/                    # ResultChart (Bar, H-Bar, Line, Area, Pie)
│   │   ├── tables/                    # Sortable/filterable DataTable + CSV export
│   │   ├── query/                     # SqlCodeBlock & SelfCorrectionTimeline
│   │   └── common/                    # Card, Badge, Button, Banner, Dialog, Toasts
│   ├── pages/
│   │   ├── OverviewPage.tsx           # /dashboard
│   │   ├── AiAnalystPage.tsx          # /analyst
│   │   ├── SqlWorkspacePage.tsx       # /sql-workspace
│   │   ├── AnalyticsExplorerPage.tsx  # /analytics
│   │   ├── DataSourcesPage.tsx        # /data-sources
│   │   ├── QueryHistoryPage.tsx       # /history
│   │   └── SettingsPage.tsx           # /settings
│   ├── App.tsx
│   ├── main.tsx
│   └── index.css
├── .env.example
├── package.json
├── tsconfig.json
└── vite.config.ts
```

## Setup & Local Development

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Configure Environment

Copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Never place API keys or backend secrets (such as `GROQ_API_KEY`) in frontend `.env` files.

### 3. Run the FastAPI Backend

Start the backend from the `backend` branch (default `http://localhost:8000`, CORS preconfigured for `http://localhost:5173`):

```bash
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Start the Frontend Dev Server

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Available Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Start Vite development server on port `5173` |
| `npm run typecheck` | Run TypeScript type checking (`tsc --noEmit`) |
| `npm run lint` | Run ESLint across TypeScript/TSX files |
| `npm run build` | Type-check and build production bundle into `dist/` |
| `npm run preview` | Preview the production build locally |

## Backend API Integration & Notes

Connected to all existing FastAPI endpoints:

- `GET /api/health` — backend connectivity, DB status, and `llm_configured` boolean.
- `GET /api/schema` — tables, columns, PK/FK constraints, categorical hints, sample rows, date ranges.
- `POST /api/query` — English, Hinglish, and Hindi Text-to-SQL with self-correction traces and chart recommendations.
- `POST /api/upload` — multi-file `.csv` / `.xlsx` / `.xlsm` upload (up to 12 files, 20 MB each).
- `POST /api/upload/reset` — reset active dataset back to `retail_india.db`.
- `GET /api/dashboard/summary` — Retail India and uploaded/multi-period KPIs & breakdowns.

**Known backend capability gaps handled transparently:**

- **Direct raw SQL execution:** No `POST /api/sql/execute` endpoint exists on the backend, so `/sql-workspace` offers a syntax-highlighted scratchpad, schema reference insertion, formatting, copying, and live execution through `POST /api/query`.
- **Persistent query history:** No server-side history endpoint exists, so `/history` and `/dashboard` display real in-memory telemetry for the active browser session only.

## Screenshots

_Placeholder: add screenshots of Overview (`/dashboard`), AI Analyst (`/analyst`), SQL Workspace (`/sql-workspace`), Analytics Explorer (`/analytics`), and Data Sources (`/data-sources`)._
