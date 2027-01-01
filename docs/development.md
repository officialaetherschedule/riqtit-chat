# Development

## Repository layout

```
apps/api    Python backend  (FastAPI + SQLAlchemy + PostgreSQL)
apps/web    Next.js frontend
docs/       Project documentation
```

## Backend

Requires Python 3.12+ and a PostgreSQL server.

```bash
cd apps/api
pip install -e ".[dev]"

export RIQTIT_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/riqtit
export RIQTIT_ADMIN_PASSWORD=dev-password        # seeds the admin user on first boot

uvicorn app.main:app --reload                    # http://localhost:8000/docs
```

On first boot the API creates its schema and seeds default roles,
permissions, settings and the admin user. In production disable this and use
Alembic (`RIQTIT_AUTO_CREATE_TABLES=false`, `RIQTIT_SEED_DEFAULTS=false`).

### Tests

```bash
python -m pytest tests -q
```

The test suite needs its own database (set `RIQTIT_DATABASE_URL`). Each test
runs against a truncated-and-reseeded schema. Realtime tests boot a real
uvicorn server on port 8770.

### Migrations (Alembic)

```bash
python -m alembic upgrade head                      # apply
python -m alembic revision --autogenerate -m "msg"  # create
```

### Lint / types

```bash
python -m ruff check app tests
python -m mypy app
```

## Frontend

Requires Node 22+.

```bash
cd apps/web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev   # http://localhost:3000
```

Checks:

```bash
npx tsc --noEmit
npm run build
```

## Conventions

- Backend: routers stay thin; domain logic lives in `app/services`; only
  services commit transactions and publish realtime events. Wire shapes are
  centralized in `app/serializers.py`; realtime streams in
  `app/realtime/protocol.py`.
- Frontend: API access only through `src/lib/api.ts`; realtime only through
  `src/lib/ws.ts`; server state lives in `src/store/AppContext.tsx`.
