# GetLeads

Lean sales prospecting stack - **DeepSeek** for ICP reasoning + **Apify** for LinkedIn people search. No Supabase, no OpenAI.

## Structure

```
getleads/
  backend/     Python stdlib server
  frontend/    Vite + React (3 pages only)
```

## Pipeline

1. DeepSeek turns your ICP into LinkedIn search filters  
2. Apify runs `harvestapi/linkedin-profile-search` (optional URL enrich via `harvestapi/linkedin-profile-scraper`)  
3. DeepSeek scores each profile for fit  

## Pages

1. **Home** - start here  
2. **Find Prospects** - define ICP and run a search  
3. **Results** - view scored leads from a run  

## Setup

```bash
cd getleads
copy backend\.env.example backend\.env   # fill DEEPSEEK_API_KEY + APIFY_API_TOKEN
cd frontend && npm install && cd ..
npm install                              # root: concurrently for one-command dev
npm run dev                              # backend auto-reload + Vite HMR
```

Open http://localhost:5173 (API on http://127.0.0.1:8000)

### Run separately

```bash
# Backend with auto-restart on .py / .env changes
cd backend
python dev_server.py

# Frontend (Vite already hot-reloads on save)
cd frontend
npm run dev
```

One-shot backend without watching: `python server.py`

## Env keys

| Variable | Purpose |
|----------|---------|
| `DEEPSEEK_API_KEY` | DeepSeek chat API |
| `APIFY_API_TOKEN` | Apify token (same as MCP) |
| `OPENAI_API_KEY` | Optional; used when `LLM_GUIDE_PROVIDER=openai` |
| `APIFY_LINKEDIN_SEARCH_ACTOR` | default `harvestapi/linkedin-profile-search` |
| `APIFY_LINKEDIN_PROFILE_ACTOR` | default `harvestapi/linkedin-profile-scraper` |
| `APIFY_PROFILE_SCRAPER_MODE` | `Short` (cheap) or `Full` |
| `CORS_ORIGINS` | Frontend origin(s); set to Railway URL in production |
| `AUTH_EMAIL` / `AUTH_PASSWORD` | Login credentials |
| `DATABASE_URL` | Postgres URL (Railway). If unset, local SQLite under `backend/data/` |

Full Railway variable list: `backend/railway.env.example`

## Deploy on Railway (frontend + backend + Postgres)

Ship as **three** services (separate GitHub repos):

| Service | Repo |
|---------|------|
| Backend API | [getleads-backend](https://github.com/eyobelakew/getleads-backend) |
| Frontend UI | [getleads-frontend](https://github.com/eyobelakew/getleads-frontend) |
| Postgres | Railway plugin |

1. Deploy **backend** from `backend/` (`Dockerfile` + `railway.toml`).
2. Add **Postgres**; on backend set `DATABASE_URL=${{Postgres.DATABASE_URL}}` plus keys from `backend/railway.env.example`.
3. Generate a backend domain; set frontend `VITE_API_BASE` to that URL (build-time).
4. Deploy **frontend** from `frontend/`.
5. Set backend `CORS_ORIGINS` to the frontend public URL.

Locally leave `DATABASE_URL` / `VITE_API_BASE` unset (SQLite + Vite proxy).

```bash
cd backend && pip install -r requirements.txt
```
