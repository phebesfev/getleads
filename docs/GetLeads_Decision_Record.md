# GetLeads: Decision Record

Version 1, 18 December 2026. Owner: Feven (backend). Frontend: teammate.

How to use this record. Every implementation step, code review and design answer is
checked against this document. If something here is wrong, change it here first, with a
line in the change log at the end, then change the code. The thesis documentation (v8)
stays the stable base. Anything beyond it lives in the implementation docs and is listed
here as added.

## 1. Guiding principles

## 1. Trust. The system never invents facts. Every claim about a lead has a source, and

unknowns are shown as unknowns.
## 2. No wasted time or credits. Never contact the same person twice, and never contact

someone who said no. Every paid call is counted and capped.
## 3. Nothing slips through the cracks. Replies, due follow-ups and the best next lead are

always visible on one screen.
## 4. The seller stays in control. The seller reviews the profile and approves every

message. There is no auto-send and no auto-reply.
## 5. The document follows a good architecture. The documented architecture is the

stable core. Extensions are allowed if they follow best practices and help the seller.

## 2. Final architecture (simple terms)

Three tiers, one deployable backend (a modular monolith).

## 1. Web app (React + TypeScript). Talks only to the API.

## 2. API layer (FastAPI, /api/v1 ). Checks who you are and your role, validates input,

applies paging and a consistent error format, and passes requests to one module.
## 3. Eight business modules. Auth and users, Profile, Lead search, Messaging, Contacts,

Insights, History and export, Settings. All business rules live here.
## 4. Data and outside services.

  - One database reached only through repositories that always filter by user_id .
  - Outside services reached only through connectors: Apify (lead search and
website fetch), DeepSeek (profile, search planning, scoring, insights), OpenAI
(message drafting), SMTP/IMAP (seller’s mailbox).

  - Timers inside the backend: follow-up check and reply sync.
### Plug-in points (where we may add things without touching the core):

- Connectors: a new lead source, AI provider or channel is one new file behind an
interface.
- Search stages: the search is an ordered list of stages. Stages can be added or
reordered.
- Prompts: stored as versioned files, not inside code.
- Timers: a new background check is one more scheduled job.
- Future add-on: an MCP server could wrap the same service layer.

## 3. Decisions

Area              Decision                               Why

Backend           FastAPI (Python), Pydantic v2          Matches the doc, typed, gives
framework                                                OpenAPI for the frontend contract

Database          SQLAlchemy 2.0 plus Alembic.           Real tables, foreign keys and
SQLite (WAL) now, Postgres-ready       migrations. Moving to Postgres is
a config change

Data model        The 12 tables of the doc, plus         Persisted jobs survive restarts.
jobs , evidence , usage (added)        Evidence makes scoring
trustworthy. Usage tracks cost

Tenancy           Base repository always applies         Forgetting the filter must be
user_id                               impossible

Auth              Salted password hash (argon2 or        Replaces the prototype’s
bcrypt), short-lived tokens, roles,    hardcoded login
deactivated users blocked

Secrets            .env only. Mailbox secret             Doc 2.4.3
encrypted at rest. Keys redacted
in logs. /health shows only true
or false

Long tasks        Persisted staged pipeline with a       Replaces threads and in-memory
job runner. Marked failed at           dicts
startup if left running

Area               Decision                            Why

AI calls           One provider per task, set in       Predictable, safe, cheap
config. No silent fallback. JSON
output validated by Pydantic.
Timeouts and retries. Batches of
about 10 for scoring

Prompt safety      Scraped text is wrapped and         Doc BR-07 and 2.4.3
treated as data. Scores are
computed by the app from five
capped factors

Sending            Outbox states: draft, approved,     Never double-send, never send
queued, sent or failed. Pre-send    unapproved
re-check and idempotency

Deployment         Docker, one container serving API   Simple
and built frontend, reverse proxy
for HTTPS

Quality            ruff, mypy, pytest with fake        Maintainable
connectors, one test per business
rule, CI

Frontend           OpenAPI is the contract. Typed      Two people working in parallel
contract           TypeScript client generated from
it

## 4. Explicitly not used

- n8n: the workflow is the product and the checks must run inside one database
transaction. It would also add a second system to deploy.
- A2A: there are no separate agents from different parties to connect.
- MCP server: not needed for the web app. Kept as a future change case (doc section
2.6.2): a thin wrapper over the service layer.
- Autonomous tool-choosing agents, multi-agent systems: unpredictable cost and
behavior, and they conflict with seller approval.
- Auto-sending or auto-replying: the seller stays in control.
- Fine-tuning, vector database: not justified at this scale.

One-line positioning for the documentation: GetLeads is an AI-assisted workflow with
bounded, validated model calls and human approval, not an autonomous agent.

## 5. Agentic and AI concepts that are used

- Prompt chaining (website to product to buyers to research to profile).
- Bounded evaluate-and-retry loop (“widen search”), capped and off by default.
- Routing: provider chosen per task.
- Parallel batches for scoring.
- Human in the loop: profile review and message approval.
- Deterministic guardrails: check that evidence really appears in the profile text, scan
drafts for invented numbers and banned phrases.
- Evals and tracing: a saved set of 20 to 30 profiles with expected score ranges, and
logging of every AI call’s input, output and cost.
- Retrieval of insights by SQL filters (category, channel, outcome).

## 6. Business rules to enforce (from the documentation)

- Approval is stored with version and time. Any change to the body or address resets it
(BR-01). Send re-checks the approved version.
- Follow-up wait days and the maximum number of follow-ups come from the seller’s
settings (BR-02).
- A recorded reply cancels pending follow-ups (BR-03).
- Do-not-contact people are never drafted for, sent to, or returned in searches, and the
record survives deleting a search (BR-04).
- People are de-duplicated and grouped by company (BR-05).
- Score is the sum of five capped factors: role authority 25, product use case 35,
industry and market 20, geography 10, evidence quality 10 (BR-07).
- A search runs only from a reviewed profile (BR-08).
- Result count is 1 to 100, default 20 (BR-13).
- Language suggestion per contact, changeable by the seller (BR-09).
- LinkedIn, SMS and phone are copy-and-mark-sent only (BR-10).
- Every query is scoped to the signed-in seller. Deactivated users cannot sign in (BR-11,
BR-12).

- Contact statuses follow the doc’s seven (BR-14). Do-not-contact is its own table, not a
status.
- Deleting a search keeps saved contacts (BR-15).
- Email and phone are kept only when the public page prints them. No guessing.

## 7. Features in build order

(doc) = in the documentation. (added) = beyond it.

Foundation

## 1. Project setup, config, database tables, error format, health check (doc)

## 2. Job runner and usage log of AI and Apify calls (added)

Accounts 3. Register, log in, roles (doc) 4. Admin manages users (doc)

Profile 5. Website or description becomes an editable customer profile (doc) 6. Save,
reopen, delete profiles, with a review step before searching (doc)

Lead search 7. Search plan, LinkedIn and web research, de-duplication (doc) 8. Exclude
already-contacted people, earlier results and do-not-contact (doc) 9. Evidence-based
score with reasons, sources and unknowns (doc, strengthened) 10. Optional wider search
when results are weak, off by default (added) 11. Save selected leads as contacts (doc)

Messaging 12. Draft per channel, English or Amharic (doc) 13. Edit, regenerate, approve
(doc) 14. Send email through the seller’s mailbox with pre-send check, once only (doc) 15.
Copy-and-mark-sent for LinkedIn, SMS and phone (doc)

Follow-through 16. Contact statuses and a Today screen: replies, follow-ups due, best
next lead (doc) 17. Read replies from the mailbox, or paste them in (doc) 18. Follow-up
drafts, stopped when a reply arrives (doc) 19. Do-not-contact list (doc) 20. Suggested
reply classification that the seller confirms (added)

Learning and finishing 21. Insights from replies that improve later drafts (doc) 22. Search
history, delete a search while keeping contacts, CSV export (doc) 23. Per-seller settings
(doc) 24. Hardening: tests, scoring evaluation set, credit-usage view (added)

## 8. How we build

Vertical slices, not layers. Each slice has a migration, models, repository, service, router,
tests and a doc update, and ends with something the frontend teammate can use.

- Slice 0: features 1 and 2
- Slice 1: features 3 and 4
- Slice 2: features 5 and 6
- Slice 3: features 7 to 11
- Slice 4: features 12 to 15
- Slice 5: features 16 to 20
- Slice 6: features 21 to 24
### Working rules

- The prototype server.py keeps running as a reference until each part is ported, then
that part is deleted.
- Record real Apify and AI responses as test fixtures, so tests run offline and cost
nothing.
- Write one test per business rule.
- Update this record and the thesis document at the end of every slice.
Definition of done for a slice: tests pass, ruff and mypy are clean, the OpenAPI is
updated, the frontend can call it, and this record is current.

## 9. Port map from the prototype ( server.py )

Keep the logic: website to profile chain, evidence-only prompt rules, company-size
sanitizing, headcount mapping, search input builder, score clamping, exclusion and ICP
signature logic, outreach and follow-up prompts, insights extraction.

Drop: the hand-written HTTP server and routing, hardcoded login, in-memory run and job
dicts, the JSON-blob store, dev_server.py , the paid email-finder mode.

### Bugs to fix during the port

## 1. No real authentication: the token is never checked and data has no owner.

## 2. Server-side fetch of user URLs can reach internal addresses. Validate the URL and

block private ranges.
## 3. Update endpoints merge the whole request body. Use explicit update schemas.

## 4. Error handlers return raw exception text to the client.

## 5. AI output is matched to profiles by list position, and the dedup fallback key never

matches. Match by profile URL or id.
6. llm_chat silently switches provider.

## 7. One seller’s rules (custom software and AI services) are baked into shared prompts.

Move them into profile data.
## 8. Runs left as “running” after a restart are never closed.

## 10. Assumptions and open items

Item                          Current decision                Status

FastAPI instead of the        FastAPI                         Open: confirm that stdlib-
prototype’s stdlib server                                     only was not forced by a
deployment limit

Paid email-finder             Dropped, because the doc        Decided
enrichment                    says no guessing of contact
details

Widen-search passes           Optional and off by default     Decided

Contact playbook (talking     Generated when the seller       Decided
points and opener)            opens a lead, not for every
lead

Contact statuses              The doc’s seven statuses,       Decided
do-not-contact as a table

Settings                      Per seller, including sender    Decided
details and maximum follow-
ups

Real-time progress            Polling first, server-sent      Decided
events later if needed

## 11. Thesis document sections to revise later

- 3.1 Architecture: add the job runner, evidence, usage log and plug-in points.
- 3.2.2 Data model: add jobs , evidence , usage .
- Messaging business rules: outbox states.
- Search sources and a short section on cost control.
- 2.6.2 Change cases: MCP add-on.

## 12. Change log

Date         Change

2026-12-18   Version 1 created from the architecture and
feature discussions
