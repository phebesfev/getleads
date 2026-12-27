# GetLeads Implementation Progress

This file tracks what has been built in simple terms, aligned with [GetLeads_Decision_Record.md](GetLeads_Decision_Record.md).

## Completed

### 1. Foundation & Job Runner (Features 1 and 2)
- **Web server & config**: Set up FastAPI with `.env` settings (API keys stay out of code).
- **Database & migrations**: Set up SQLite (WAL mode) with SQLAlchemy 2.0 and Alembic, and created the `jobs` table.
- **Health & errors**: Added `/health` (checks the database and shows `true`/`false` for each API key) and a single consistent JSON error format.
- **Job runner**: Added `POST /api/v1/jobs` and `GET /api/v1/jobs/{job_id}` to run background tasks and save their progress. On startup, any job left `running` from a crash/restart is marked `failed`.
- **Docker, CI & OpenAPI**: Added `Dockerfile`, GitHub Actions CI (`ruff`, `mypy`, `alembic`, `pytest`), and live `/openapi.json` for the frontend.

### 2. Accounts: Register, Log In, Roles (Feature 3)
- **Users table & migration**: Added `users` table (`id`, `email`, `hashed_password`, `role`, `is_active`, `created_at`) and `jobs.user_id` foreign key.
- **Security**: Added `argon2` password hashing, short-lived JWTs, and `get_current_user` / `require_admin` dependencies (blocking deactivated users).
- **Tenancy**: Added `BaseRepository` that always filters queries by `user_id`.
- **Auth endpoints**: Added `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, and `GET /api/v1/auth/me`.

### 3. Profile from a Website (Feature 5)
- **URL safety**: Added `validate_public_url` to block non-HTTP(S) schemes and private/local IP addresses.
- **Connectors**: Added `website.py` (fetch & clean text) and `deepseek.py` (JSON completions).
- **Staged job**: Registered `profile_from_website` in `JobRunner` (5 progress steps, wrapped `<website_data>`, Pydantic-validated `DraftProfile`).
- **Endpoint & offline test**: Added `POST /api/v1/profiles/from-website` and offline fixture tests.

### 4. Profile Management & Admin Users (Features 4 and 6)
- **`customer_profiles` table**: Added `CustomerProfile` model + Alembic migration, scoped by `user_id` via `BaseRepository` and marked `is_reviewed = True` on save (BR-08).
- **Profile CRUD**: Added `POST/GET/PATCH/DELETE /api/v1/profiles` endpoints.
- **Admin Users**: Added `GET/POST/PATCH /api/v1/admin/users` (protected by `require_admin`) to list, create, edit roles, and deactivate/re-enable accounts.

### 5. Finding People: Search Plan, Discovery & De-duplication (Feature 7)
- **Models & migration**: Added `search_runs`, `companies`, `leads`, and `usage` tables.
- **Discovery pipeline**: Added Apify connector, AI search planner, `lead_search` job handler (deduplicates by `linkedin_url`, groups by `Company`, logs paid calls to `usage`).
- **Endpoints & tests**: Added `POST /api/v1/searches` (enforces `is_reviewed` per BR-08), `GET /api/v1/searches/{run_id}`, `GET /api/v1/searches/{run_id}/leads`, and offline fixture tests.

### 6. Exclusion & Evidence-Based Scoring (Features 8 and 9)
- **Models & migration**: Added `do_not_contact` and `evidence` tables.
- **Exclusion**: Skips leads on `do_not_contact` or already seen in earlier searches for the same profile.
- **Batch scoring**: Scores leads in batches of 10 using 5 capped factors (`0–20` each, `0–100` total), source-backed claims, and `unknowns`.

### 7. Contacts & Message Drafting (Sending Slice)
- **Models & migration**: Added `contacts` and `messages` tables (with `BR-01` approval version/timestamp fields).
- **Drafting & approval**: Added `message_drafter.py` (AI drafting + usage logging + banned-phrase guard) and `/api/v1/contacts` endpoints (create, list, update, draft, edit, approve with automatic approval reset on edit).

### 8. SMTP Sending & Mailbox Settings (Sending Slice)
- **Settings table & migration**: Added `settings` table (`interface_language`, `follow_up_days=5`, `max_follow_ups=3`, plus SMTP fields with encrypted password).
- **Crypto & SMTP**: Added `crypto.py` (`Fernet` encryption derived from `SECRET_KEY`) and `smtp.py` connector.
- **Endpoints & tests**: Added `GET/PUT /api/v1/settings` and `POST /api/v1/contacts/{contact_id}/messages/{message_id}/send` (re-checks `BR-01` approval version, prevents double-sends, sets `follow_up_at`).

### 9. Replies (Feature 17)
- **`replies` table**: Added `Reply` model + Alembic migration (`reply_text`, `channel`, `outcome`, `asks_to_stop`, `external_message_id`, `received_at`).
- **IMAP sync & manual paste**: Added `imap.py` connector and `POST /api/v1/replies`, `GET /api/v1/replies`, and `POST /api/v1/replies/sync` (deduped by `external_message_id`, cancels pending follow-ups per `BR-03`).

### 10. Statuses & Today Screen (Feature 16)
- **Automatic status updates**: Promotes `sent`/`waiting` contacts to `follow_up_due` when `follow_up_at` passes and `follow_up_count < max_follow_ups`.
- **Today endpoint**: Added `GET /api/v1/today` returning `replies_to_answer`, `follow_ups_due`, and `best_next_leads` (uncontacted leads sorted by `fit_score`).

### 11. Follow-up Drafts (Feature 18)
- **Follow-up drafting**: Added `draft_follow_up_message` and `POST /api/v1/contacts/{contact_id}/follow-up` (drafts based on earlier sent message, never auto-sent).
- **`BR-02` enforcement**: Blocks follow-ups after a reply or once `follow_up_count >= max_follow_ups`, and increments `follow_up_count` when a follow-up is sent.

### 13. Insights (Feature 21)
- **`insights` table & service**: Added `Insight` model + Alembic migration (`category`, `channel`, `observation`, `outcome`, optional `reply_id`).
- **Extraction & retrieval**: Added `POST /api/v1/insights/from-reply/{reply_id}`, `POST/GET/DELETE /api/v1/insights` (with SQL filters by `category`, `channel`, `outcome`), and fed relevant past insights into `message_drafter.py`.

### 14. History & CSV Export (Feature 22)
- **Search history & `BR-15` delete**: Made `leads.run_id` nullable and added `GET /api/v1/searches` and `DELETE /api/v1/searches/{run_id}` (deletes uncontacted leads & evidence while keeping contacted leads and contacts).
- **CSV export**: Added `GET /api/v1/searches/{run_id}/export` and `GET /api/v1/contacts/export`.

## Up Next

### 3. Profile from a Website (Feature 5)
- Port website analysis from `legacy/server.py` into a job, with URL validation, validated AI output, and progress steps.
