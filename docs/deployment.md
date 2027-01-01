# Deployment

## Docker images

Published from `main` by the `release` workflow:

- `ghcr.io/officialaetherschedule/riqtit-api:latest` (and `:<commit sha>`)
- `ghcr.io/officialaetherschedule/riqtit-web:latest` (and `:<commit sha>`)

The web image takes a build argument for the API URL (it is compiled into the
client bundle):

```bash
docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com -t riqtit-web ./apps/web
```

## docker compose

`docker-compose.yml` in the repo root runs PostgreSQL, the API and the web
app. Copy `.env.example` to `.env` and at minimum change
`RIQTIT_ADMIN_PASSWORD`.

## Environment variables (API)

| Variable                     | Default                                    | Purpose                              |
| ---------------------------- | ------------------------------------------ | ------------------------------------ |
| `RIQTIT_DATABASE_URL`        | `postgresql+asyncpg://riqtit:riqtit@db:5432/riqtit` | PostgreSQL DSN              |
| `RIQTIT_AUTO_CREATE_TABLES`  | `true`                                     | create schema on boot (dev only)     |
| `RIQTIT_SEED_DEFAULTS`       | `true`                                     | seed roles/permissions/admin (dev)   |
| `RIQTIT_ADMIN_USERNAME`      | `admin`                                    | seeded admin username                |
| `RIQTIT_ADMIN_EMAIL`         | `admin@example.com`                        | seeded admin email                   |
| `RIQTIT_ADMIN_PASSWORD`      | –                                          | required for admin seeding           |
| `RIQTIT_CORS_ORIGINS`        | `*`                                        | comma-separated allowed origins      |
| `RIQTIT_UPLOAD_DIR`          | `./data/uploads`                           | file storage path                    |
| `RIQTIT_TOKEN_EXPIRE_DAYS`   | `0` (never)                                | login token lifetime                 |
| `RIQTIT_NOTIFY_BRIDGE`       | `false`                                    | Postgres LISTEN/NOTIFY fan-out for multi-instance deployments |
| `RIQTIT_SITE_URL`            | `http://localhost:3000`                    | public site URL                      |

## Production checklist

1. Set `RIQTIT_AUTO_CREATE_TABLES=false`, run `alembic upgrade head` instead.
2. Set `RIQTIT_SEED_DEFAULTS=false` after the first boot (admin is created).
3. Terminate TLS at a reverse proxy; point `RIQTIT_CORS_ORIGINS` and
   `NEXT_PUBLIC_API_URL` at your real domains.
4. Persist the `uploads` volume and the PostgreSQL data volume.
5. Run `RIQTIT_NOTIFY_BRIDGE=true` on every instance if you scale the API
   beyond one process/container.
