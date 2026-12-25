# Bahir Dar University
# Bahir Dar Institute of Technology
# Faculty of Computing

# Requirement Design Document (RDD)
## for
## Industrial project on GetLeads: An AI-Assisted Sales Prospecting System

Submitted to the Faculty of Computing in partial fulfillment of the requirements for the degree of Bachelor of Science in ________________________________

### Group members

| No. | Name | ID Number |
| --- | --- | --- |
| 1 | ________________________ | _________________ |
| 2 | ________________________ | _________________ |
| 3 | ________________________ | _________________ |
| 4 | ________________________ | _________________ |
| 5 | ________________________ | _________________ |
| 6 | ________________________ | _________________ |

**Advisor:** ____________________________________

**2026**

Bahir Dar University, Bahir Dar Institute of Technology

> Fill in the program, member names, ID numbers, advisor name, and signatures before submission. This document continues from the Requirement Analysis Document. Requirements keep the same identifiers.

---

## Declaration

The project is our own and has not been presented for a degree in any other university, and all the sources of material used for the project have been duly acknowledged.

| Name | Signature |
| --- | --- |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |
| ______________________________ | ______________________________ |

**Faculty:** Computing

**Program:** ______________________

**Project title:** GetLeads: An AI-Assisted Sales Prospecting System

This is to certify that I have read this project and that, in my supervision, the students’ performance is fully adequate, in scope and quality, as a project for the degree of Bachelor of Science.

| Name of advisor | Signature |
| --- | --- |
| ______________________________ | ______________________________ |

**Examining committee members**

| Examiner | Signature | Date |
| --- | --- | --- |
| 1. Examiner 1 ___________________ | | |
| 2. Examiner 2 ___________________ | | |

It is approved that this project has been written in compliance with the formatting rules laid down by the faculty.

---

## Roles and Responsibilities of the Group Members

| Task | Student 1 | Student 2 | Student 3 | Student 4 | Student 5 | Student 6 |
| --- | --- | --- | --- | --- | --- | --- |
| Architectural and component design | | | | | | |
| Deployment design | | | | | | |
| Design class and persistent model | | | | | | |
| User interface design | | | | | | |
| Access control | | | | | | |
| Implementation of the prospecting flow | | | | | | |
| Testing and evaluation | | | | | | |
| Document review and formatting | | | | | | |

---

## Acknowledgment

We thank our advisor, ______________________________, for reviewing the design of GetLeads. The Faculty of Computing provided the document structure used here. DeepSeek, OpenAI, and Apify are external services used by the design. They are not part of the source code we claim as original.

---

## List of acronyms

| Acronym | Expansion |
| --- | --- |
| API | Application Programming Interface |
| CORS | Cross-Origin Resource Sharing |
| HTTP | Hypertext Transfer Protocol |
| ICP | Ideal Customer Profile |
| JSON | JavaScript Object Notation |
| REST | Representational State Transfer |
| SPA | Single Page Application |
| SQL | Structured Query Language |
| UI | User Interface |

---

## List of Figures

| Figure | Title | Section |
| --- | --- | --- |
| 3.1 | Component diagram | 3.1.1 |
| 3.2 | Deployment diagram | 3.1.2 |
| 3.3 | Design class model | 3.2.1 |
| 3.4 | Persistent model | 3.2.2 |
| 3.5 | Workspace screen structure | 3.3 |

---

## List of Tables

| Table | Title | Section |
| --- | --- | --- |
| 3.1 | Component responsibilities | 3.1.1 |
| 3.2 | Persistent tables | 3.2.2 |
| 3.3 | Access control | 3.4 |
| 4.1 | Implementation map | Chapter 4 |
| 5.1 | Test cases | Chapter 5 |

---

## Table of Contents

1. Declaration
2. Roles and Responsibilities
3. Acknowledgment
4. List of acronyms
5. List of Figures
6. List of Tables
7. Abstract
8. Chapter 3: System Design
9. Chapter 4: Implementation
10. Chapter 5: Testing and Evaluation
11. References
12. Appendices

---

## Abstract

This design document describes how GetLeads is built. The browser is a React workspace. One Python server handles login, profile jobs, searches, outreach, contacts, and settings, and it can also serve the built pages. Records live in SQLite or PostgreSQL. DeepSeek plans and scores. OpenAI writes messages. Apify fetches public pages and LinkedIn profiles. The design goals are a clear sales flow, evidence-based scores, and a search that still returns people when one model reply is unreadable. The later chapters map the design onto the source files and record the checks that were run on the working system.

---

# Chapter 3: System Design

## Design goals

| Goal | How the design meets it |
| --- | --- |
| End user clarity | One workspace. Long jobs report a step sentence instead of a silent wait. |
| Performance | Web queries in one step run together. A reviewed profile does not repeat that web pass at the start of a people search. Scores are requested in groups of four. |
| Dependability | Optional later search passes cannot erase the current prospect list. A cut-off JSON array is repaired when the completed objects are still valid. |
| Integrity | Prompts forbid invented headcount, revenue, email, and phone. |
| Security | Secrets stay on the server. The public page does not receive the database or the API keys. |
| Change | Model and database choices are configuration, not a rewrite of the screens. |

## 3.1 Architectural Design

GetLeads is a client-server system with four logical parts.

1. **Web workspace.** React routes for the landing page, login, and the signed-in screens.
2. **Application server.** A Python HTTP API. It owns the prospecting steps and the business rules.
3. **Data store.** SQLite or PostgreSQL behind one store module.
4. **External services.** DeepSeek, OpenAI, and Apify. The browser never calls them directly.

Coupling is one-way. The workspace depends on the API. The API depends on the store and the external services. The store does not know about screens. The external services do not know about contacts or settings. Cohesion is by feature: profile jobs, sales runs, outreach, contacts, and knowledge each have their own functions, and they share the store.

```mermaid
flowchart LR
  UI[Web workspace]
  API[Application server]
  DB[(SQLite or PostgreSQL)]
  DS[DeepSeek]
  OA[OpenAI]
  AP[Apify]
  UI -->|HTTP JSON| API
  API --> DB
  API --> DS
  API --> OA
  API --> AP
```

### 3.1.1 Component modeling

**Figure 3.1. Component diagram**

```mermaid
flowchart TB
  subgraph browser [Browser]
    pages[Pages and router]
    auth[Session store]
    apiClient[API client]
  end
  subgraph server [GetLeads server]
    http[HTTP handler]
    icp[ICP job component]
    sales[Sales run component]
    outreach[Outreach component]
    contacts[Contact component]
    store[Store component]
  end
  pages --> auth
  pages --> apiClient
  apiClient --> http
  http --> icp
  http --> sales
  http --> outreach
  http --> contacts
  icp --> store
  sales --> store
  outreach --> store
  contacts --> store
```

**Table 3.1. Component responsibilities**

| Component | Provides | Requires |
| --- | --- | --- |
| Pages and router | Screens UI-01 to UI-09 | API client, session |
| Session store | Current user for the browser session | Login response |
| API client | Calls under `/api` | HTTP handler |
| HTTP handler | JSON routes for auth, ICP, runs, contacts, knowledge, outreach, settings | Feature components |
| ICP job | Website-to-profile job, progress, cancel | DeepSeek, Apify, store |
| Sales run | Search, score, playbook, progress | DeepSeek, Apify, store, contacts for exclusion |
| Outreach | Draft message, learn from reply, draft follow-up | OpenAI, knowledge store |
| Contact | Create, update, list, follow-up refresh, delete | Store, settings |
| Store | CRUD for profiles, runs, contacts, knowledge, settings | SQLite or PostgreSQL |

The ICP component and the sales component both use Apify and DeepSeek, but they do not call each other. The sales component reads a finished profile that the user submitted. That keeps a cancelled profile job from changing a search that already started.

### 3.1.2 Deployment Modeling

**Figure 3.2. Deployment diagram**

```mermaid
flowchart TB
  subgraph userPC [User computer]
    browser[Web browser]
  end
  subgraph appHost [Application host]
    api[Python server on port 8000]
    files[Built React files]
    sqlite[(SQLite file)]
  end
  subgraph optional [Optional hosted data]
    pg[(PostgreSQL)]
  end
  subgraph vendors [Vendor cloud]
    deepseek[DeepSeek API]
    openai[OpenAI API]
    apify[Apify API]
  end
  browser -->|HTTP| api
  api --- files
  api --> sqlite
  api -.->|only if DATABASE_URL is set| pg
  api -->|HTTPS| deepseek
  api -->|HTTPS| openai
  api -->|HTTPS| apify
```

On a local machine the browser, the Python process, the built files, and the SQLite file are on one computer. The three vendor APIs stay on the internet. If `DATABASE_URL` is set, the SQLite file is not used and PostgreSQL may be on another machine. The browser still talks only to the GetLeads server.

## 3.2 Detail Design

### 3.2.1 Design class model

**Figure 3.3. Design class model**

```mermaid
classDiagram
  class UserSession {
    +String email
    +String name
    +String token
  }
  class IcpInput {
    +String companyName
    +String productDescription
    +String[] targetRoles
    +String[] targetIndustries
    +String[] targetGeographies
    +String companySize
    +String extraCriteria
    +String[] customerOrgTypes
    +String[] painPoints
    +String[] opportunityGaps
    +int maxItems
    +String[] linkedinProfileUrls
    +String searchLanguage
  }
  class SavedIcp {
    +String id
    +String name
    +String websiteUrl
    +String companySummary
    +String icpRationale
    +String createdAt
    +String updatedAt
    +save() SavedIcp
    +update() SavedIcp
    +delete() bool
  }
  class IcpJob {
    +String id
    +String status
    +String step
    +String stepLabel
    +String detail
    +String error
    +start() IcpJob
    +cancel() IcpJob
  }
  class SalesRun {
    +String id
    +String name
    +String status
    +String icpSignature
    +bool excludePreviousForIcp
    +String error
    +create() SalesRun
    +execute() void
    +delete() bool
  }
  class Prospect {
    +String name
    +String title
    +String company
    +String linkedinUrl
    +String location
    +String phone
    +String email
    +float fitScore
    +String fitReason
    +Map fitBreakdown
    +String[] fitEvidence
    +String[] fitGaps
    +String salesReadiness
    +String recommendedChannel
    +String opener
  }
  class Contact {
    +String id
    +String name
    +String status
    +String channel
    +String ourMessage
    +String replyText
    +String contactedAt
    +upsert() Contact
    +refreshStatus() Contact
  }
  class KnowledgeEntry {
    +String id
    +String observation
    +String category
    +String exampleDo
    +String exampleDont
    +String outcome
    +String channel
    +add() KnowledgeEntry
    +delete() bool
  }
  class AppSettings {
    +int followUpDays
    +get() AppSettings
    +update(int days) AppSettings
  }
  SavedIcp *-- IcpInput
  IcpJob --> IcpInput
  SalesRun *-- IcpInput
  SalesRun *-- Prospect
  Contact --> Prospect
  KnowledgeEntry --> Contact
  AppSettings --> Contact
```

Visibility in the implementation is module-level rather than a class hierarchy. The design types above are the JSON objects the server stores and returns. Methods map to functions: `SalesRun.execute` is `execute_run`, `IcpJob.start` is `create_icp_job`, and `Contact.refreshStatus` is `_refresh_contact_status`.

Main attribute types:

| Type | Fields and types |
| --- | --- |
| IcpInput | Strings and string lists as named above. `maxItems` is an integer from 1 to 100. `searchLanguage` is `english`, `amharic`, or `both`. |
| SalesRun.status | `pending`, `running`, `completed`, or `failed` |
| IcpJob.status | `running`, `completed`, `failed`, or `cancelled` |
| Prospect.fitBreakdown | Integers: role authority 0–25, product use case 0–35, industry 0–20, geography 0–10, evidence quality 0–10 |
| Contact.status | `drafted`, `contacted`, `awaiting_reply`, `follow_up_due`, `replied`, `interested`, `booked`, `closed`, or `do_not_contact` |
| KnowledgeEntry.outcome | `interested`, `objection`, `not_now`, `wrong_person`, `booked`, `no_reply`, or `other` |

### 3.2.2 Persistent model

The database is relational. Each business object is stored as a JSON payload plus the columns needed for lookup. This is not an object database. The payload keeps nested lists without a large set of child tables. Lookup columns keep status and identity checks fast.

**Figure 3.4. Persistent model**

```mermaid
erDiagram
  SAVED_ICPS {
    text id PK
    text payload
    text updated_at
  }
  KNOWLEDGE {
    text id PK
    text payload
    text updated_at
  }
  CONTACTS {
    text id PK
    text payload
    text updated_at
    text status
    text company_norm
    text linkedin_norm
  }
  RUNS {
    text id PK
    text payload
    text updated_at
    text status
    text created_at
  }
  META {
    text key PK
    text value
  }
```

**Table 3.2. Persistent tables**

| Table | Primary key | Other columns | Payload contents | Relationships |
| --- | --- | --- | --- | --- |
| saved_icps | id, text | payload text, updated_at text | Saved profile name, website, summary, and the ICP object | None in the database. The run copies the ICP into its own payload. |
| runs | id, text | payload text, updated_at text, status text, created_at text | Run name, ICP, prospects, progress, error | Prospects are nested in the payload. Status is repeated as a column. |
| contacts | id, text | payload text, updated_at text, status text, company_norm text, linkedin_norm text | Name, title, company, links, channel, messages, reply | `linkedin_norm` and `company_norm` support exclusion. Status supports follow-up. |
| knowledge | id, text | payload text, updated_at text | Lesson, examples, outcome, channel, prospect snapshot | Logical link to a contact is inside the payload, not a foreign key. |
| meta | key, text | value text | Settings such as follow-up days | One settings record for the whole workspace. |

There is no foreign-key constraint from `runs` to `saved_icps`, because a search keeps its own copy of the profile. Deleting a saved profile does not delete history. `contacts.linkedin_norm` is not unique in the schema. The application matches an existing contact before it inserts another row.

SQLite and PostgreSQL use the same five tables. The server chooses PostgreSQL only when `DATABASE_URL` is set.

## 3.3 User Interface Design

**Figure 3.5. Workspace screen structure**

```text
+------------------+--------------------------------------+
| G  GetLeads      | Sales workspace                      |
| Workspace        |                                      |
| Overview         |  Page title                          |
| Find prospects   |  Short hint                          |
| Saved ICPs       |                                      |
| Prospect space   |  Main panel: form, list, or detail   |
| Search history   |                                      |
| Settings         |                                      |
|                  |                                      |
| [avatar] name    |                                      |
| Log out          |                                      |
+------------------+--------------------------------------+
```

| Screen | Layout decision |
| --- | --- |
| Landing | Full page, no sidebar. One path into login. |
| Login | Centered email and password. The error is on the form. |
| Overview | Four count cards and a list of the latest searches. A primary action starts a new search. |
| Find prospects | The website and profile form stay visible while the step text changes. Cancel is available during a profile job. |
| Saved ICPs | A list. Each row opens the profile. Delete is a separate action. |
| Results | Status, the latest step, and people ordered by fit. A missing score stays visible. Completed runs also offer View ICP, Find more, and Delete. |
| Prospect workspace | Identity at the top, then channel and draft, then status and the reply form. |
| Settings | One numeric field for follow-up days. |

The sidebar marks the active page. Empty lists say what is missing and link to Find prospects. Buttons that start paid work are explicit, because a search spends API credit.

## 3.4 Access control and security

**Table 3.3. Access control**

| Actor | May do | May not do |
| --- | --- | --- |
| Anonymous visitor | Open the landing page and submit login | Open workspace data, start a search, or read contacts |
| Signed-in sales user | All workspace features in Chapter Two | Read server API keys, the database file, or another deployment’s data |
| Application server | Call DeepSeek, OpenAI, and Apify with the server keys | Return those keys to the browser |
| External APIs | Answer the server’s requests | Read the contact database |

The login check compares the submitted email and password with `AUTH_EMAIL` and `AUTH_PASSWORD`. A match returns a random token, which the browser stores under `getleads_session` and uses only to show or hide pages. The Python routes do not read that token. Anyone who can reach port 8000 can call the API without logging in. A public deployment must check the token on every API request. `/contacted` and `/learn` are not separate screens. They redirect into the prospect workspace.

CORS allows only the configured frontend origins. Passwords and keys are loaded from the environment file and are not placed in the React source. Prospect text is stored in the local database and should be treated as confidential sales data.

---

# Chapter Four: Implementation

The implementation follows the object design with Python functions and React components. The running server is the standard-library program `backend/server.py`. It does not require a web framework. `backend/store.py` is the persistence component. The interface is in `frontend/src`.

**Table 4.1. Implementation map**

| Design element | Implementation |
| --- | --- |
| HTTP handler | `Handler` in `backend/server.py` |
| Login | `POST /api/auth/login` |
| ICP job | `create_icp_job`, `_run_icp_job`, `cancel_icp_job` |
| Sales run | `create_run`, `execute_run` |
| Scoring | `score_prospects`, `_score_profile_batch`, `extract_json` |
| Web research | `google_research`, `research_candidate_companies` |
| Outreach | `compose_outreach`, `compose_follow_up`, `learn_from_reply` |
| Contacts | `upsert_contact`, `update_contact`, `list_contacts` |
| Settings | `store.get_settings`, `store.update_settings` |
| Screens | `frontend/src/pages/*.tsx` and `DashboardLayout.tsx` |
| Routes | `frontend/src/App.tsx` |

The search implementation keeps the dependability rule in code. Groups of four profiles are scored, and at most three groups run at the same time. A group that still cannot be parsed is returned as people with an empty score. One wider pass is the default maximum. If that pass throws, the people from the first score are the ones saved.

```python
def score_prospects(icp, profiles):
    """Score people in small groups so one bad reply cannot drop the run."""
    if not profiles:
        return []
    batches = [profiles[i : i + 4] for i in range(0, len(profiles), 4)]

    def score_once(batch):
        try:
            return _score_profile_batch(icp, batch)
        except Exception:
            try:
                return _score_profile_batch(icp, batch)  # one retry
            except Exception:
                # Keep the person. Ask the user to review the fit by hand.
                return [_unscored_prospect(profile) for profile in batch]

    # One group stays on this thread. Several groups share the wait.
    ...
```

```python
def extract_json(text):
    """Read model output. If the array was cut off, keep the last complete object."""
    # 1. Strip a markdown fence.
    # 2. Parse the text.
    # 3. If that fails, parse the repaired text.
    # 4. If the array is unfinished, close it after the last complete item.
    ...
```

JSON repair was checked with a cut-off array. The completed first object was kept and the unfinished second object was dropped. That check does not call a paid API.

The interface starts with `AuthProvider`. `RequireAuth` sends an unsigned user to `/login`. Signed-in routes render `DashboardLayout` and the page for `/workspace`, `/find`, `/icps`, `/outreach`, `/results`, and `/settings`. The Vite development server proxies `/api` and `/health` to port 8000. The production build is static files, and `server.py` serves them from `frontend/dist`.

Local start is `python server.py` in `backend`, after the environment file contains the API keys. The process listens on port 8000.

---

# Chapter Five: Testing and Evaluation

Testing checked the running server, the login rule, a real profile job, stored searches, and the JSON repair used after a failed score.

**Table 5.1. Test cases**

| ID | Case | Input / setup | Expected result | Observed result |
| --- | --- | --- | --- | --- |
| T-01 | Health | `GET /health` on the local server | Status ok, and the three providers reported from configuration | Pass. DeepSeek, OpenAI, and Apify were configured. Database was SQLite. |
| T-02 | Home page | `GET /` | The built interface returns HTTP 200 | Pass. |
| T-03 | Bad login | Wrong password | HTTP 401 and no workspace session | Pass. The server log recorded 401, then a later correct login recorded 200. |
| T-04 | Profile job | A real website submitted from Find prospects | The job reaches ready, or fails with a readable error | Pass. Job `52d04cd4-67e4-4ae2-ab45-aa68a9f82d71` completed with the draft ready for review. |
| T-05 | Earlier searches | Stored runs | Completed runs keep their people | Pass. Three older runs were completed with 2, 3, and 2 prospects. |
| T-06 | Broken score reply | Ruthina Essentials search before the repair | The run must not pretend success if scoring crashes | The run failed and saved 0 people. The error was invalid JSON from the model during a later scoring pass. |
| T-07 | JSON repair | A cut-off JSON array and a fenced object with a trailing comma | The parser returns the complete value only | Pass. The first object was kept. `{"a": 1,}` inside a fence parsed as `{"a": 1}`. |
| T-08 | Restart after the fix | Stop the old process and start `server.py` again | Health and the home page still respond | Pass. `/health` returned ok and `/` returned 200. |

**Evaluation against the objectives**

| Objective | Evaluation |
| --- | --- |
| Sign in to a workspace | Met. Wrong credentials are rejected and a valid pair is accepted. |
| Draft and review a customer profile | Met on the observed website job. |
| Score people from evidence | Met on older completed runs. The Ruthina run showed that a bad model reply used to fail the whole search. The code now repairs a cut-off array, retries a group, and otherwise keeps the person. |
| Avoid repeated people | Implemented by contact exclusion and the optional same-profile exclusion. |
| Draft outreach and learn from replies | Implemented and available in the prospect workspace. A new live message was not sent during this test, so no extra API credit was spent. |
| Keep data after restart | Met. The restarted server loaded the saved runs from SQLite. |

**Remaining evaluation limit.** T-06 is a historical failure, not a second paid rerun of that search. A full new search would spend DeepSeek, OpenAI, and Apify credit and was not launched only to time the fix. The parser test and the code path cover the failure that was observed.

---

## References

Apify. (n.d.). *Apify API documentation*. https://docs.apify.com/api

DeepSeek. (n.d.). *DeepSeek API documentation*. https://api-docs.deepseek.com/

OpenAI. (n.d.). *OpenAI API reference*. https://platform.openai.com/docs/api-reference

PostgreSQL Global Development Group. (n.d.). *PostgreSQL documentation*. https://www.postgresql.org/docs/

React. (n.d.). *React documentation*. https://react.dev/

SQLite Consortium. (n.d.). *SQLite documentation*. https://www.sqlite.org/docs.html

---

## Appendices

**Appendix A. Main HTTP routes**

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/auth/login` | Log in |
| POST | `/api/icp/from-website` | Start a profile job |
| GET | `/api/icp/jobs/{id}` | Read profile-job progress |
| POST | `/api/icp/jobs/{id}/cancel` | Cancel a profile job |
| GET, POST | `/api/icps` | List or save profiles |
| PUT, DELETE | `/api/icps/{id}` | Update or delete one profile |
| GET, POST | `/api/sales/runs` | List or start searches |
| GET, DELETE | `/api/sales/runs/{id}` | Read or delete one search |
| POST | `/api/outreach/compose` | Draft a message |
| POST | `/api/outreach/follow-up` | Draft a follow-up |
| GET, POST | `/api/contacts` | List or save contacts |
| PUT, DELETE | `/api/contacts/{id}` | Update or delete one contact |
| GET, POST | `/api/knowledge` | List or add lessons |
| POST | `/api/knowledge/from-reply` | Learn from a reply |
| GET, PUT | `/api/settings` | Read or update follow-up days |
| GET | `/health` | Provider and database status |

**Appendix B. Environment values**

| Name | Purpose |
| --- | --- |
| `DEEPSEEK_API_KEY` | Scoring and profile work |
| `OPENAI_API_KEY` | Message and lesson writing |
| `APIFY_API_TOKEN` | Page, web, and LinkedIn collection |
| `AUTH_EMAIL`, `AUTH_PASSWORD`, `AUTH_NAME` | The single login |
| `DATABASE_URL` | Optional PostgreSQL connection |
| `CORS_ORIGINS` | Allowed browser origins |
| `LLM_WORK_PROVIDER` | Default `deepseek` |
| `LLM_GUIDE_PROVIDER` | Default `openai` |

**Appendix C. Relation to the analysis document**

Functional identifiers FREQ-1 through FREQ-25, use cases UC-01 through UC-10, and business rules BR-01 through BR-12 are defined in the Requirement Analysis Document. This design does not renumber them.
