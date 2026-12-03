# Document Copilot

A multi-tenant RAG research assistant, conceptually similar to NotebookLM. Users upload private documents (PDF, DOCX, TXT, MD) into named collections and chat with a citation-grounded AI agent that can search one or several collections at once.

It began as a single-corpus chatbot over SEC 10-K filings for a fictional research firm ([docs/client-brief.md](docs/client-brief.md)) and was extended into a per-user platform.

## Features

- **Collections and uploads.** Files go to Supabase Storage under a per-user path, then a FastAPI background task parses, chunks and embeds them through a tracked status machine (`uploaded → parsing → chunking → embedding → ready | failed`). When a batch finishes, the LLM proposes a collection name unless the user has set one.
- **Multi-collection chats.** Each chat links to one or more collections; retrieval (pgvector semantic search + Postgres full-text, fused with reciprocal rank fusion and de-duplicated) spans all of them.
- **Citation-grounded agent.** A PydanticAI agent answers only through bounded retrieval tools and returns structured citations. A fail-closed validator (`backend/app/grounding/validator.py`) replaces any answer citing a chunk that was not actually retrieved in that turn with a safe fallback.
- **Two independent isolation layers.**
  1. *Application scoping:* every retrieval query and tool filters by the chat's collection ids **and** the authenticated user id, both taken from server-side context, never from the model.
  2. *Postgres Row-Level Security:* request sessions run as Supabase's `authenticated` role with the caller's id as `auth.uid()` (`backend/app/database/session.py`), so owner-only policies apply to every query the API makes, not just to PostgREST/Storage.

  `backend/tests/security/test_tenant_isolation.py` tests each layer on its own against the real database: user B attempting to read, search, delete, rename, link or insert user A's data.

## Stack

| Layer              | Choice                                                         |
| ------------------ | -------------------------------------------------------------- |
| Backend            | Python + FastAPI                                               |
| Frontend           | Vite + React SPA + TypeScript                                  |
| Database           | Supabase Postgres (users, chats, collections, documents, chunks) |
| Migrations         | SQLAlchemy models + Alembic                                    |
| Retrieval          | Supabase `pgvector` + Postgres full-text search                |
| Auth               | Supabase Auth (email only)                                     |
| File storage       | Supabase Storage                                               |
| Agent              | PydanticAI                                                     |
| LLM                | Gemini (default) or OpenAI, via `LLM_BACKEND`                  |
| Embeddings         | Local `BAAI/bge-small-en-v1.5` (default) or OpenAI, via `EMBEDDING_BACKEND` |
| Hosting            | Railway                                                        |

## Repo layout

```text
document-copilot/
├── AGENTS.md           # agent instructions (read first)
├── README.md           # this file
├── data/               # local corpus + download script (payloads gitignored)
├── docs/
│   └── client-brief.md # the client one-pager
├── backend/            # FastAPI service
└── frontend/           # React SPA (Vite)
```

## Prerequisites

Install these before setting up `backend/` or `frontend/`:

| Tool | Version | Used for | Install |
| ---- | ------- | -------- | ------- |
| [Python](https://www.python.org/downloads/) | 3.12+ | Backend runtime | OS package manager or python.org |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | latest | Backend deps + `data/download.py` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Node.js](https://nodejs.org/) | 20+ (LTS) | Frontend toolchain | nodejs.org or `nvm install --lts` |
| [pnpm](https://pnpm.io/installation) | latest | Frontend package manager | `corepack enable && corepack prepare pnpm@latest --activate` |

You also need a Supabase project ([docs/guides/supabase-setup.md](docs/guides/supabase-setup.md)) and a [Gemini API key](https://aistudio.google.com/apikey) (or an OpenAI key with `LLM_BACKEND=openai`).

## Running locally

To be added during the build. Setup guides:

- [Supabase](docs/guides/supabase-setup.md) — account, hosted project (dashboard or CLI)
- [Backend](docs/guides/backend-setup.md)
- [Frontend](docs/guides/frontend-setup.md)

## Tests

From `backend/`:

```bash
uv run python -m pytest -m "not integration"   # fast unit suite
uv run python -m pytest -m integration          # live Supabase DB; isolation tests roll back all writes
```

## Sample SEC data (optional)

The original corpus. Use the standalone downloader to fetch a small local 10-K sample from SEC EDGAR.
Edit the params at the top of `data/download.py`, especially `USER_AGENT`, then run:

```bash
uv run data/download.py
```

By default this downloads the latest 5 10-K filings for AAPL, MSFT, NVDA, AMZN, and GOOGL into year folders under `data/downloads/` and writes a `manifest.json`.
Downloaded files are gitignored; the `data/` folder itself stays in git for the script and notes.
