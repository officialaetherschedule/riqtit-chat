# Architecture

## Components

```
┌────────────┐     REST (X-Auth-Token)      ┌──────────────────┐
│  Next.js   │ ───────────────────────────▶ │   FastAPI API    │
│  web app   │     WebSocket /realtime      │   (apps/api)     │
└────────────┘ ◀─────────────────────────── └────────┬─────────┘
                                                 │ SQLAlchemy (asyncpg)
                                                 ▼
                                          ┌──────────────┐
                                          │  PostgreSQL  │
                                          └──────────────┘
```

- **apps/api** — single FastAPI service. Layers:
  - `app/api/v1/*` — thin HTTP routers (request/response shapes only)
  - `app/services/*` — domain logic (messages, rooms, users, auth, uploads),
    the only layer allowed to commit transactions and publish events
  - `app/core/*` — cross-cutting: config, security, permissions engine,
    settings registry, in-process event bus
  - `app/realtime/*` — WebSocket gateway + stream protocol
- **apps/web** — Next.js App Router client. Talks REST for reads/writes and
  one WebSocket for realtime updates.

## Data model (PostgreSQL)

| Table              | Purpose                                                          |
| ------------------ | ---------------------------------------------------------------- |
| `users`            | accounts: username, email, bcrypt password hash, status, prefs   |
| `roles` / `user_roles` | global roles: admin, user, bot, guest                         |
| `permissions`      | named grants → role names (JSONB array)                          |
| `rooms`            | conversations: `t` = `c` channel / `p` private group / `d` DM     |
| `subscriptions`    | per-user room membership: unread, mentions, room roles, last-seen |
| `messages`         | chat + system messages, threads (`tmid`/`tcount`/`tlm`), reactions, pins, stars |
| `msg_read_receipts`| per-message read tracking                                        |
| `files`            | upload/avatar metadata (bytes on disk)                           |
| `auth_sessions`    | login tokens — **only sha256 hashes are stored**                 |
| `app_settings`     | server settings registry (public/privileged)                     |

Room roles (`owner`, `moderator`, `leader`) live on the subscription row;
permission checks merge the user's global roles with their roles in the room
being acted on.

## Realtime protocol

One WebSocket endpoint, `/realtime`, speaking DDP-style JSON frames
(documented in `apps/api/app/realtime/protocol.py`). Streams:

- `stream-messages` (key = room id) — message insert/update/delete
- `stream-notify-user` (key = `<uid>/<event>`) — subscription/room changes, notifications
- `stream-notify-room` (key = `<rid>/typing`) — typing indicators
- `stream-notify-logged` — presence, settings changes

Domain code publishes through the in-process event bus
(`app/core/events.py`); the gateway enforces per-stream subscription
permissions and wraps payloads into `{"msg":"changed", ...}` frames. An
optional Postgres LISTEN/NOTIFY bridge (`RIQTIT_NOTIFY_BRIDGE=true`) fans
events out across multiple API instances.

## Authentication

1. `POST /api/v1/login` verifies the bcrypt hash and creates an
   `auth_sessions` row. The raw token is returned once; only its sha256
   digest is persisted.
2. REST calls carry `X-User-Id` + `X-Auth-Token` headers.
3. The WebSocket gateway accepts the same token via the `login` method
   (`{"resume": "<token>"}`).
4. `POST /api/v1/logout` revokes the session row.
