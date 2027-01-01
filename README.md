# Riqtit

Team chat, rewritten. A self-hosted chat platform with a **Python** backend
(FastAPI + PostgreSQL) and a **Next.js** frontend.

> The entire backend of the previous generation of this project (TypeScript)
> has been removed and replaced. This codebase is Riqtit's own: Python API,
> PostgreSQL database, Next.js web app. All documentation is ours and lives
> in [`docs/`](docs/).

## Stack

| Layer    | Technology                                          |
| -------- | --------------------------------------------------- |
| API      | Python 3.12, FastAPI, SQLAlchemy 2 (async), Pydantic |
| Database | PostgreSQL 16 (schema via Alembic)                   |
| Realtime | WebSocket gateway (DDP-style JSON frames)            |
| Web      | Next.js 15 (App Router), React 19, TypeScript        |
| Infra    | Docker, docker compose, GitHub Actions, GHCR images  |

## Quick start (Docker)

```bash
cp .env.example .env          # set RIQTIT_ADMIN_PASSWORD!
docker compose up --build
```

- Web: http://localhost:3000
- API: http://localhost:8000 (`/docs` for OpenAPI)
- First-boot seeds roles, permissions, settings and an admin user from the
  `RIQTIT_ADMIN_*` environment variables.

## Development

See [docs/development.md](docs/development.md). In short:

```bash
# backend (needs a PostgreSQL at localhost:5432)
cd apps/api
pip install -e ".[dev]"
RIQTIT_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost/riqtit \
RIQTIT_ADMIN_PASSWORD=dev-password uvicorn app.main:app --reload

# frontend
cd apps/web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

## Documentation

- [docs/architecture.md](docs/architecture.md) — system design, data model, realtime protocol
- [docs/api-reference.md](docs/api-reference.md) — REST + WebSocket reference
- [docs/development.md](docs/development.md) — local setup, tests, migrations
- [docs/deployment.md](docs/deployment.md) — images, compose, environment variables

© Riqtit. All rights reserved.
