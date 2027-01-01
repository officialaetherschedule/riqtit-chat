# API reference

Base URL: `/api/v1`. Authentication headers on every protected call:
`X-User-Id` and `X-Auth-Token`. Success envelope `{"success": true, ...}`;
lists paginate with `count`/`offset` query params and return
`{..., "count", "offset", "total"}`.

## Misc

| Method | Path              | Auth | Notes                                   |
| ------ | ----------------- | ---- | --------------------------------------- |
| GET    | `/health`         | –    | liveness                                |
| GET    | `/api/v1/info`    | –    | server info                             |
| GET    | `/api/v1/settings.public` | – | public settings (site name, registration flags) |
| GET    | `/api/v1/permissions` | ✓ | all permission → roles grants       |
| GET    | `/api/v1/roles`   | ✓    | role definitions                         |

## Auth & users

| Method | Path                        | Auth | Notes                                          |
| ------ | --------------------------- | ---- | ---------------------------------------------- |
| POST   | `/login`                    | –    | `{user, password}` → `{userId, authToken, me}` |
| POST   | `/logout`                   | ✓    | revoke current session                         |
| GET    | `/me`                       | ✓    | current user (roles, preferences)              |
| POST   | `/users.register`           | –    | public registration (gated by settings)        |
| GET    | `/users.info`               | ✓    | `userId` or `username`                         |
| GET    | `/users.list`               | ✓    | admin (`view-full-other-user-info`)            |
| POST   | `/users.create`             | ✓    | admin                                          |
| POST   | `/users.update`             | ✓    | admin                                          |
| POST   | `/users.updateOwnBasicInfo` | ✓    | name / username / email                        |
| POST   | `/users.delete`             | ✓    | admin (deactivate)                             |
| POST   | `/users.setAvatar`          | ✓    | multipart `image`                              |
| GET    | `/users.getAvatar`          | –    | `userId`/`username` → image bytes              |
| GET    | `/avatar/{username}`        | –    | convenience avatar URL                         |
| POST   | `/users.setStatus`          | ✓    | online/away/busy/offline + message             |

## Rooms: channels, groups, DMs

| Method | Path                        | Notes                                        |
| ------ | --------------------------- | -------------------------------------------- |
| GET    | `/channels.list`            | public channels                              |
| POST   | `/channels.create`          | `{name, members?, readOnly?}`                |
| POST   | `/channels.join`            | `{roomId}` or `{roomName}`                   |
| POST   | `/channels.leave`           | member leaves                                |
| POST   | `/channels.invite`          | `{roomId, userId|username}`                  |
| POST   | `/channels.kick`            | `{roomId, userId|username}`                  |
| GET    | `/channels.members`         | `roomId`                                     |
| GET    | `/channels.history`         | `roomId`, newest-first                       |
| POST   | `/channels.rename`          | `{roomId, name}`                             |
| POST   | `/channels.setTopic`        | `{roomId, topic}`                            |
| POST   | `/channels.archive` / `.unarchive` | `{roomId}`                           |
| GET/POST | `/groups.*`                | same surface for private groups (`groups.create`, `.invite`, `.kick`, `.history`, `.rename`, `.archive`, …) |
| GET    | `/im.list`                  | user's DMs                                   |
| POST   | `/im.create`                | `{username}` — creates or reuses the DM      |
| GET    | `/im.history`               | `roomId`                                     |
| GET    | `/rooms.get`                | all rooms the user belongs to                |
| GET    | `/rooms.info`               | `roomId`/`roomName`                          |
| GET    | `/spotlight`                | `query` → users + public channels            |

## Subscriptions

| Method | Path                   | Notes                                   |
| ------ | ---------------------- | --------------------------------------- |
| GET    | `/subscriptions/get`   | user's subscriptions (unread, mentions) |
| POST   | `/subscriptions.read`  | `{rid}` — clear unread/mentions         |

## Chat

| Method | Path                     | Notes                                            |
| ------ | ------------------------ | ------------------------------------------------ |
| POST   | `/chat.postMessage`      | `{rid, text}` → message                          |
| POST   | `/chat.sendMessage`      | `{message: {rid, msg, tmid?}}`                   |
| POST   | `/chat.update`           | `{roomId, msgId, text}`                          |
| POST   | `/chat.delete`           | `{roomId, msgId}`                                |
| POST   | `/chat.getMessage`       | `{msgId}`                                        |
| GET    | `/chat.search`           | `roomId`, `searchText`                           |
| POST   | `/chat.react`            | `{msgId, reaction, reverse?}`                    |
| POST   | `/chat.pin` / `/chat.unpin` | `{messageId}`                                 |
| POST   | `/chat.star` / `/chat.unstar` | `{messageId}`                              |
| GET    | `/chat.getThreadMessages` | `tmid` — thread replies (asc)                  |

## Uploads

| Method | Path                        | Notes                                       |
| ------ | --------------------------- | ------------------------------------------- |
| POST   | `/rooms.upload/{rid}`       | multipart `file` (+ `description`)          |
| GET    | `/file-upload/{fileId}`     | download/inline; `?download=1` forces save  |

## WebSocket `/realtime`

DDP-style JSON frames. Streams: `stream-messages` (room events),
`stream-notify-user` (`<uid>/subscriptions-changed`, `<uid>/rooms-changed`,
`<uid>/notification`), `stream-notify-room` (`<rid>/typing`),
`stream-notify-logged` (presence, settings changes). Full frame reference in
`apps/api/app/realtime/protocol.py`.
