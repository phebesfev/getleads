# GetLeads Backend

Python stdlib HTTP API + SQLite (local) or Postgres (`DATABASE_URL`).

## Local

```bash
copy .env.example .env   # fill keys
pip install -r requirements.txt
python dev_server.py     # or: python server.py
```

API: http://127.0.0.1:8000 — health: `/health`

## Railway

Separate service. Set `DATABASE_URL` from the Postgres plugin (`${{Postgres.DATABASE_URL}}`), API keys, `AUTH_*`, and `CORS_ORIGINS` to the frontend public URL.
