<p align="center">
  <img src="branding/riqtit-logo.png" alt="Riqtit logo" width="360" />
</p>

<h1 align="center">Riqtit</h1>

<p align="center">
  Self-hosted team chat that stays on infrastructure you control.<br/>
  <img src="https://img.shields.io/badge/version-9.1.2-blue" alt="Version 9.1.2" />
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License: MIT" />
</p>

Riqtit is a self-hosted communications platform for teams that want their conversations to stay on servers they own. It is written in TypeScript, runs on the Meteor platform, and stores its data in MongoDB.

## Features

- **Channels and direct messages** — public and private rooms for team collaboration, direct messages for one-on-one conversations, and threads for focused discussions.
- **Voice and video calls** — audio calls, video conferencing, and screen sharing.
- **File sharing** — drag-and-drop uploads with configurable storage backends.
- **Livechat** — talk to customers, users, or citizens right from your workspace.
- **Roles and permissions** — role-based access control for administration and moderation.
- **Integrations** — incoming and outgoing webhooks plus a REST API to connect external systems.
- **Internationalization** — the interface is translated into many languages.

## Quick start (Docker Compose)

The repository ships a one-command production stack in [`deploy/docker-compose.yml`](deploy/docker-compose.yml): the app on port 3000 and a bundled MongoDB 7 configured as a single-node replica set, with its data kept in a named Docker volume.

```bash
git clone https://github.com/officialaetherschedule/riqtit-chat.git
cd riqtit-chat
docker compose -f deploy/docker-compose.yml up -d
```

Then open <http://localhost:3000>. Before exposing the service beyond localhost, set `ROOT_URL` in the compose file to the URL users will actually visit.

### Plain Docker alternative

If you prefer not to use Compose, run MongoDB and the app as two containers on a shared network:

```bash
docker network create riqtit

# MongoDB as a single-node replica set (required)
docker run -d --name riqtit-mongo --network riqtit \
  docker.io/bitnami/mongodb:7.0 \
  mongod --replSet rs0 --bind_ip_all
docker exec riqtit-mongo mongosh --quiet --eval 'rs.initiate()'

# Riqtit app
RIQTIT_IMAGE=registry.rocket.chat/rocketchat/rocket.chat:9.1.2  # the community edition build of the upstream version this fork is based on; see DEPLOYMENT.md to build your own image instead
docker run -d --name riqtit --network riqtit -p 3000:3000 \
  -e ROOT_URL='http://localhost:3000' \
  -e MONGO_URL='mongodb://riqtit-mongo:27017/riqtit?replicaSet=rs0' \
  -e MONGO_OPLOG_URL='mongodb://riqtit-mongo:27017/local?replicaSet=rs0' \
  "$RIQTIT_IMAGE"
```

### First run

On the first visit the setup wizard walks you through creating the first admin account and the initial workspace settings.

You can also bootstrap the first admin non-interactively with environment variables; they only take effect while no admin user exists yet. Setting `ADMIN_PASS` triggers the bootstrap, optionally combined with `ADMIN_USERNAME`, `ADMIN_NAME`, `ADMIN_EMAIL` (and `ADMIN_EMAIL_VERIFIED=true` to pre-verify the address).

## Configuration

Riqtit is configured through environment variables. The most used ones:

| Variable | Purpose |
|----------|---------|
| `MONGO_URL` | MongoDB connection string for the application database. |
| `MONGO_OPLOG_URL` | Connection string for the replica set's `local` (oplog) database. |
| `ROOT_URL` | The public URL of the deployment; affects generated links, OAuth callbacks, and email content. |
| `PORT` | HTTP port the server listens on (default `3000`). |
| `OVERWRITE_SETTING_<SettingId>` | Overrides an admin setting by its ID on startup, e.g. `OVERWRITE_SETTING_Log_Level=2`. |
| `ADMIN_PASS` | Triggers the first-admin bootstrap on startup when no admin user exists; combine with `ADMIN_USERNAME`, `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_EMAIL_VERIFIED`. |

## Development

Prerequisites:

- Node.js `>=22.22.3 <23` or `>=24.15.0 <25` (pinned range in the root `package.json`; Volta users get `24.22.3` automatically)
- Yarn `4.18.1` (shipped via Corepack: `corepack enable`)
- Meteor `3.5.2` (pinned in `apps/meteor/.meteor/release`)
- MongoDB — see the replica-set note below
- 16 GB of RAM or more for building from source

```bash
./scripts/check-deps.sh --install   # optional helper that checks Node, Yarn and Meteor versions
yarn                                # install all workspaces (slow the first time)
yarn build                          # build the workspace packages the app loads
cd apps/meteor
yarn dev                            # Meteor server + web client with hot reload
```

Then open <http://localhost:3000> and complete the setup wizard.

A MongoDB replica set is required, in development as in production: MongoDB transactions and change streams — both used by the app — only work against a replica set. For local development, Meteor can start a bundled single-node replica set automatically; to use an external MongoDB instead, export `MONGO_URL` (and `MONGO_OPLOG_URL`) in your shell before starting the app. Production deployments should always provide `MONGO_OPLOG_URL` pointing at the replica set's `local` database.

For a deeper developer guide see [docs/getting-started.md](docs/getting-started.md), and [docs/local-dev/troubleshooting.md](docs/local-dev/troubleshooting.md) when something does not work.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for production guidance: the bundled Compose stack, the MongoDB replica-set requirement, reverse proxy and TLS, persistent volumes, backup and restore, upgrades, and building your own image from this source.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report issues, propose features, and open pull requests.

## Security

Please report vulnerabilities responsibly — see [SECURITY.md](SECURITY.md). Do not open public issues for security problems.

## License

Riqtit is released under the [MIT license](LICENSE).

## Acknowledgements

Riqtit is a fork of [Rocket.Chat](https://github.com/RocketChat/Rocket.Chat), an open-source team communications platform licensed under the MIT license. Riqtit builds on the work of Rocket.Chat Technologies Corp. and the upstream project's contributors — thank you.

- [CREDITS.md](CREDITS.md) — attribution details for the upstream project
- [LICENSE](LICENSE) — the MIT license text for this repository
