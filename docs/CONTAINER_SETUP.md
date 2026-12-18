# Container Setup

## Scope

This project publishes one container: the Python Tokscale API server.

- API image: included here; exposes port `3000`.
- Database: SQLite or PostgreSQL.
- CLI/TUI: separate upstream container or local binary.
- AI session files: belong on the CLI/TUI host/container, not the API container.

Do not copy upstream web or PostgreSQL variables into this API container.

## Build

```bash
docker build -t tokscale-api:latest .
```

Podman:

```bash
podman build -t localhost/tokscale-api:latest .
```

Docker builds this image from Python 3.12, installs the project wheel, creates a non-root `appuser`, exposes port `3000`, and runs `tokscale-api`.

## SQLite

SQLite is the default local deployment.

```bash
cp .env.example .env
```

Set public origin and container database path:

```dotenv
TOKSCALE_API_URL=https://tokscale.example.com
TOKSCALE_DATABASE_URL=sqlite:////app/data/tokscale-api.db
```

Run Docker:

```bash
docker run -d \
  --name tokscale-api \
  --restart unless-stopped \
  --env-file .env \
  -p 3000:3000 \
  -v tokscale-api-data:/app/data \
  tokscale-api:latest
```

Run Podman:

```bash
podman run -d \
  --name tokscale-api \
  --restart unless-stopped \
  --env-file .env \
  -p 3000:3000 \
  -v tokscale-api-data:/app/data:Z \
  localhost/tokscale-api:latest
```

Checks:

```bash
curl --fail http://localhost:3000/health
docker inspect --format '{{json .State.Health}}' tokscale-api
```

Podman health/status:

```bash
curl --fail http://localhost:3000/health
podman inspect --format '{{json .State.Health}}' tokscale-api
```

Persistent named storage is required to preserve users, tokens, submissions, OAuth state, and groups across container replacement or restart.

## PostgreSQL

Create network and database:

```bash
docker network create tokscale

docker run -d \
  --name tokscale-postgres \
  --network tokscale \
  --restart unless-stopped \
  -e POSTGRES_DB=tokscale \
  -e POSTGRES_USER=tokscale \
  -e POSTGRES_PASSWORD=change-this-password \
  -v tokscale-postgres-data:/var/lib/postgresql/data \
  postgres:16-alpine
```

Configure API:

```dotenv
TOKSCALE_API_URL=https://tokscale.example.com
TOKSCALE_DATABASE_URL=postgresql://tokscale:change-this-password@tokscale-postgres:5432/tokscale
```

Run API:

```bash
docker run -d \
  --name tokscale-api \
  --network tokscale \
  --restart unless-stopped \
  --env-file .env \
  -p 3000:3000 \
  -v tokscale-api-data:/app/data \
  tokscale-api:latest
```

- Supported providers: SQLite and PostgreSQL only.
- Legacy `postgres://` URLs are normalized to PostgreSQL.
- Use container DNS names, not `localhost`, for sibling PostgreSQL containers.
- PostgreSQL supports shared databases and multiple API workers more reliably than SQLite.

## API settings

| Variable | Behavior |
| --- | --- |
| `TOKSCALE_HOST` | Bind host; `0.0.0.0` in image, `127.0.0.1` outside Docker. |
| `TOKSCALE_PORT` | HTTP port; default `3000`. |
| `TOKSCALE_API_URL` | Public HTTPS origin; no trailing slash. |
| `TOKSCALE_FAVICON_URL` | Optional favicon URL. |
| `TOKSCALE_DATABASE_URL` | SQLite or PostgreSQL SQLAlchemy URL. |
| `REQUIRE_OAUTH` | Require OAuth; default `true`. |
| `USE_GITHUB_OAUTH` | Enable automatic GitHub endpoints. |
| `OAUTH_CLIENT_ID` | OAuth client ID. |
| `OAUTH_CLIENT_SECRET` | OAuth client secret. |
| `OAUTH_AUTHORIZATION_URL` | Generic provider authorization endpoint. |
| `OAUTH_TOKEN_URL` | Generic provider token endpoint. |
| `OAUTH_USERINFO_URL` | Generic provider user-info endpoint. |
| `OAUTH_PROVIDER_NAME` | Display name in login UI. |
| `OAUTH_SCOPES` | Generic provider scopes. |
| `OAUTH_USERNAME_FIELD` | Username claim; generic default `sub`. |
| `OAUTH_AVATAR_URL_FIELD` | Avatar claim; generic default `picture`. |
| `OAUTH_DISPLAY_NAME_FIELD` | Display-name claim; generic default `name`. |
| `OAUTH_GROUPS_FIELD` | Optional claim/claim path for leaderboard Groups. |
| `OAUTH_GROUPS_ALLOWED` | Optional comma-separated login allowlist. |
| `TOKSCALE_BOOTSTRAP_TOKEN` | Optional initial API token; requires username. |
| `TOKSCALE_BOOTSTRAP_USERNAME` | Optional initial username; requires token. |
| `TOKSCALE_BOOTSTRAP_AVATAR_URL` | Optional bootstrap avatar. |
| `TOKSCALE_BOOTSTRAP_DISPLAY_NAME` | Optional bootstrap display name. |
| `TOKSCALE_ADMIN_USERNAMES` | Comma-separated administrator usernames. |
| `TOKSCALE_LEADERBOARD_ADMIN_ONLY` | Restrict global leaderboard to admins; default `false`. |

## OAuth

GitHub:

```dotenv
USE_GITHUB_OAUTH=true
OAUTH_CLIENT_ID=your_github_client_id
OAUTH_CLIENT_SECRET=your_github_client_secret
```

GitHub callback:

```text
https://tokscale.example.com/oauth/callback
```

Generic OAuth:

```dotenv
OAUTH_PROVIDER_NAME=Your Provider
OAUTH_CLIENT_ID=your_client_id
OAUTH_CLIENT_SECRET=your_client_secret
OAUTH_AUTHORIZATION_URL=https://issuer.example/authorize
OAUTH_TOKEN_URL=https://issuer.example/token
OAUTH_USERINFO_URL=https://issuer.example/userinfo
OAUTH_SCOPES=openid profile email
OAUTH_USERNAME_FIELD=sub
OAUTH_AVATAR_URL_FIELD=picture
```

Optional GitHub organization/team groups:

```dotenv
OAUTH_GROUPS_FIELD=groups
OAUTH_GROUPS_ALLOWED=acme,acme/platform
```

- `OAUTH_GROUPS_FIELD=groups` with no allowlist enables read-only group aggregation.
- `OAUTH_GROUPS_ALLOWED` restricts login; absence allows every authenticated OAuth user.
- GitHub requests `read:org` when group settings are present.
- Provider callback must exactly match `TOKSCALE_API_URL/oauth/callback`.

## Reverse proxy

Terminate HTTPS at the proxy and forward traffic to API port `3000`.

Loopback-only container mapping:

```bash
docker run -d \
  --name tokscale-api \
  --restart unless-stopped \
  --env-file .env \
  -p 127.0.0.1:3000:3000 \
  -v tokscale-api-data:/app/data \
  tokscale-api:latest
```

Proxy target:

```text
http://127.0.0.1:3000
```

Public origin:

```dotenv
TOKSCALE_API_URL=https://tokscale.example.com
```

Forward host/protocol headers according to proxy configuration so externally visible URLs remain consistent.

## CLI/TUI container

The CLI/TUI container is separate. It reads host AI sessions and stores credentials locally; it does not belong in this API image.

CLI variables:

| Variable | Use |
| --- | --- |
| `TOKSCALE_API_URL` | Public API origin. |
| `TOKSCALE_API_TOKEN` | Existing token for headless submission. |
| `TOKSCALE_DEVICE_ID` | Optional stable device ID. |
| `TOKSCALE_DEVICE_NAME` | Optional device display name. |
| `TOKSCALE_CONFIG_DIR` | Absolute CLI config directory override. |
| `TOKSCALE_EXTRA_DIRS` | Additional session roots. |

Persistent config:

```bash
mkdir -p "$HOME/.config/tokscale" "$HOME/.cache/tokscale"

docker run --rm -it \
  -e HOME=/home/tokscale \
  -e TOKSCALE_API_URL=https://tokscale.example.com \
  -v "$HOME/.config/tokscale:/home/tokscale/.config/tokscale" \
  -v "$HOME/.cache/tokscale:/home/tokscale/.cache/tokscale" \
  tokscale-tui:latest
```

Add existing session directories read-only:

```bash
docker run --rm -it \
  -e HOME=/home/tokscale \
  -e TOKSCALE_API_URL=https://tokscale.example.com \
  -v "$HOME/.config/tokscale:/home/tokscale/.config/tokscale" \
  -v "$HOME/.cache/tokscale:/home/tokscale/.cache/tokscale" \
  -v "$HOME/.claude:/home/tokscale/.claude:ro" \
  -v "$HOME/.codex:/home/tokscale/.codex:ro" \
  -v "$HOME/.copilot:/home/tokscale/.copilot:ro" \
  tokscale-tui:latest
```

Mount only directories that exist. Docker creates missing bind sources as root and can cause ownership problems.

Headless submit:

```bash
docker run --rm \
  -e TOKSCALE_API_URL=https://tokscale.example.com \
  -e TOKSCALE_API_TOKEN=tt_replace_me \
  -v "$HOME/.config/tokscale:/home/tokscale/.config/tokscale" \
  tokscale-tui:latest submit
```

Keep tokens out of shell history and image layers.

## Container differences

| Setting | This API container | Upstream CLI/TUI container | Upstream web container |
| --- | --- | --- | --- |
| Purpose | FastAPI/NiceGUI API and social UI | Scans AI session stores and submits usage | Separate upstream web stack |
| `TOKSCALE_API_URL` | Server public origin | API origin | Not used |
| `TOKSCALE_API_TOKEN` | Not a server setting | Headless authentication | Not used |
| `TOKSCALE_DATABASE_URL` | SQLite/PostgreSQL server database | Not used | Not used |
| `DATABASE_URL` / `DATABASE_SSL` | Not used | Not used | Upstream database variables |
| `APP_URL` | Not used | Not used | Upstream public web origin |
| `OAUTH_*` / `USE_GITHUB_OAUTH` | Server OAuth configuration | Not used; API owns browser flow | Separate upstream OAuth implementation |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Not used; use `OAUTH_*` | Not used | Upstream web credentials |
| `TOKSCALE_CONFIG_DIR` | Not used | CLI config override | Not used |
| Session mounts | Not included | Mount host AI session directories | Not applicable |

Do not set upstream variables such as `APP_URL`, `DATABASE_URL`, `GITHUB_CLIENT_ID`, or `GITHUB_CLIENT_SECRET` expecting this Python API to consume them.

## Troubleshooting

- `/health` must return `{"status":"ok"}`.
- OAuth callback denied: verify exact callback URL and `TOKSCALE_API_URL`.
- Wrong public URL: set HTTPS origin without trailing slash and restart.
- SQLite data missing: mount `/app/data` and use `/app/data/tokscale-api.db`.
- Database hostname fails: use Docker network service/container name.
- Unsupported database: use SQLite or PostgreSQL.
- CLI cannot reach API: set `TOKSCALE_API_URL` in CLI environment.
- CLI cannot see sessions: create host source directory before bind-mounting it.
- Config permissions fail: run container with matching UID/GID or correct bind-directory ownership.
- Startup OAuth failure: configure OAuth credentials or set `REQUIRE_OAUTH=false` for explicit unsecured/test use.
