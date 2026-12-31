# Deploying Riqtit

Riqtit is a Meteor application backed by MongoDB. This guide covers the bundled Docker Compose stack, the MongoDB replica-set requirement, reverse proxying, persistent data, backups, upgrades, and building your own image from this source.

## Requirements

- A host with Docker and Docker Compose.
- MongoDB deployed as a **replica set** (see below).
- A stable value for `ROOT_URL` — the public URL users visit.

## The MongoDB replica-set requirement

Riqtit requires MongoDB to run as a replica set, not as a standalone server. MongoDB transactions and change streams — both used by the application — only work against a replica set, and production deployments also wire `MONGO_OPLOG_URL` to the replica set's `local` (oplog) database. A single-node replica set is sufficient: the bundled Compose stack and the local development setup both use one.

## Quick production start (bundled Compose)

[`deploy/docker-compose.yml`](deploy/docker-compose.yml) starts the app on port 3000 together with MongoDB 7 (Bitnami image) initialized as a single-node replica set named `rs0`:

```bash
cd riqtit-chat
# edit deploy/docker-compose.yml and set ROOT_URL to your public URL first
docker compose -f deploy/docker-compose.yml up -d
```

Environment variables to review in the compose file before exposing the service:

- `ROOT_URL` — set it to the URL users will visit (e.g. `https://chat.example.com`). Generated links, OAuth callbacks, and email content depend on it.
- `MONGO_URL` / `MONGO_OPLOG_URL` — already wired to the bundled MongoDB; change them only if you run your own MongoDB.
- Optional admin bootstrap variables (`ADMIN_USERNAME`, `ADMIN_PASS`, `ADMIN_EMAIL`, `ADMIN_NAME`) — commented out in the file; they only take effect while no admin user exists yet.

> The bundled compose does not enable MongoDB authentication, and the MongoDB container publishes no ports — it is reachable only from inside the Compose network. Keep it that way: do not expose MongoDB to the public internet.

## Reverse proxy and TLS

The app serves plain HTTP on `PORT` (3000 by default). In production, put it behind a reverse proxy that terminates TLS and forwards traffic to the app, and set `ROOT_URL` to the external HTTPS URL. Make sure the proxy passes WebSocket traffic as well — real-time updates rely on it (routes such as `/websocket` and `/sockjs`).

## Plain Docker alternative

For a minimal two-container setup (MongoDB + app) without Compose, see the "Plain Docker alternative" section of the [README](README.md); it uses the same environment variables.

## Persistent data

- The bundled Compose stack stores MongoDB data in the `mongodb-data` named volume, which survives `docker compose down` and image upgrades.
- The image declares a volume at `/app/uploads` (see `apps/meteor/.docker/Dockerfile.debian`). If you use filesystem-based upload storage, mount a persistent volume at that path — files stored only inside the container are lost when the container is replaced.

## Backup and restore

Back up MongoDB with `mongodump` against the Compose `mongodb` service (the Bitnami MongoDB image ships the tools):

```bash
# backup (writes an archive file in the current directory)
docker compose -f deploy/docker-compose.yml exec mongodb \
  mongodump --gzip --archive > riqtit-backup-$(date +%F).gz

# restore
docker compose -f deploy/docker-compose.yml exec -T mongodb \
  mongorestore --drop --gzip --archive < riqtit-backup-YYYY-MM-DD.gz
```

Notes:

- Always stop or quiesce writes for a consistent cold backup, or take backups from a dedicated secondary member if you scale the replica set.
- If uploads are stored on a mounted volume, back up that directory too — `mongodump` only covers the database.
- Test a restore into a scratch environment before you rely on a backup.

## Upgrading

1. Take a backup (see above).
2. Change the image tag in `deploy/docker-compose.yml` to the target version.
3. `docker compose -f deploy/docker-compose.yml up -d` — the app container is replaced; the `mongodb-data` volume persists.

Before skipping across major versions, review the upstream project's release notes between your current and target version for breaking changes and required migration steps.

## Building your own image from this source

This repository contains Dockerfiles for building an app image:

- `apps/meteor/.docker/Dockerfile.debian` — Debian-based, on a `node:24.22.3-bookworm-slim` base; runs the app as a non-root user, declares `VOLUME /app/uploads`, exposes port 3000, and starts with `node main.js`.
- `apps/meteor/.docker/Dockerfile.alpine` — Alpine-based alternative.

Both expect a completed Meteor build as the Docker build context: the build context is the `bundle/` directory produced by a Meteor server-only build, which the Dockerfile copies to `/app` and then installs the server dependencies from (`bundle/programs/server`).

Producing that build requires the Meteor toolchain and a full monorepo build, and is resource-heavy (16 GB of RAM or more — see [docs/getting-started.md](docs/getting-started.md)):

```bash
corepack enable
yarn                      # install all workspaces
yarn build                # build the workspace packages
cd apps/meteor
yarn build:ci             # builds the client bundle, then meteor build --server-only --directory /tmp/dist
```

`yarn build:ci` (defined in `apps/meteor/package.json`) writes the build output to `/tmp/dist`; the Docker build context is the `bundle` directory it produces. Consult the Dockerfiles themselves for the exact expected layout before scripting this.

## Deploying from source without Docker

Running Riqtit directly on a host is possible (Node.js, Yarn and Meteor as in the [development setup](README.md#development), plus a MongoDB replica set), but Docker is the recommended path: the bundled image and Compose stack are the configurations this repository actually tests and documents.
