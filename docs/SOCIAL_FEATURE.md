# Tokscale Social Feature

## Scope

Tokscale social features let users submit local AI usage data to a shared API, then view profiles and leaderboards.

- **CLI/TUI:** scans local provider sessions and creates the submission payload.
- **This API:** authenticates users, validates submissions, stores usage data, and serves profiles and leaderboards.
- **Provider OAuth:** authorizes browser users; the API issues its own `tt_` API tokens.

This document describes server behavior. CLI parsing and upstream Rust implementation paths are outside this repository.

## Authentication

### Supported modes

- **Device flow:** browser login for interactive CLI sessions.
- **Existing API token:** automation and CI/CD.
- **Bootstrap token:** optional server-created token for initial access.

Default: `REQUIRE_OAUTH=true`. Without OAuth configuration, startup fails. Set `REQUIRE_OAUTH=false` only for intentionally unsecured or test deployments.

### Device flow

1. CLI calls `POST /api/auth/device` with `{"deviceName":"..."}`.
2. API returns `deviceCode`, `userCode`, `verificationUrl`, `expiresIn`, and `interval`.
3. Browser opens `verificationUrl`.
4. CLI polls `POST /api/auth/device/poll` with `{"deviceCode":"..."}`.
5. After approval, poll returns a complete status with `tt_` token and user identity.

`POST /api/auth/device/authorize` accepts `{"userCode":"ABCD-EFGH"}` for an already authenticated browser session.

Response states:

- `pending`: user has not approved the code.
- `complete`: token is ready.
- `expired`: device code expired or is invalid.

### API tokens

Send a token as:

```http
Authorization: Bearer tt_your_token_here
```

Relevant endpoints:

- `GET /api/auth/token`: validate token and return user identity.
- `GET /api/auth/session`: validate browser cookie and return current user.
- `POST /api/auth/logout`: clear browser authentication cookie.
- `GET /api/settings/tokens`: list managed tokens for current user.
- `POST /api/settings/tokens`: create a named token.
- `DELETE /api/settings/tokens/{tokenId}`: revoke a token.

## OAuth configuration

`TOKSCALE_API_URL` is the public HTTPS origin used for verification links and provider callbacks:

```dotenv
TOKSCALE_API_URL=https://api.example.com
```

Register this callback with the provider:

```text
https://api.example.com/oauth/callback
```

### GitHub

```dotenv
USE_GITHUB_OAUTH=true
OAUTH_CLIENT_ID=your_client_id
OAUTH_CLIENT_SECRET=your_client_secret
```

The API configures GitHub authorization, token, user-info, and callback endpoints automatically.

### Generic OAuth or OIDC

```dotenv
OAUTH_PROVIDER_NAME=Provider Name
OAUTH_CLIENT_ID=your_client_id
OAUTH_CLIENT_SECRET=your_client_secret
OAUTH_AUTHORIZATION_URL=https://issuer.example/authorize
OAUTH_TOKEN_URL=https://issuer.example/token
OAUTH_USERINFO_URL=https://issuer.example/userinfo
OAUTH_SCOPES=openid profile email
OAUTH_USERNAME_FIELD=sub
OAUTH_AVATAR_URL_FIELD=picture
OAUTH_DISPLAY_NAME_FIELD=name
```

Generic providers require client ID, client secret, authorization URL, token URL, and user-info URL.

### Groups and login restrictions

`OAUTH_GROUPS_FIELD` identifies a string or string-array user-info claim. Dot paths such as `realm_access.roles` are supported.

```dotenv
OAUTH_GROUPS_FIELD=groups
```

Matching claim values become read-only leaderboard Groups. This setting does not restrict login.

Separate login restriction:

```dotenv
OAUTH_GROUPS_FIELD=groups
OAUTH_GROUPS_ALLOWED=engineering,platform
```

- Missing or unmatched claims deny login.
- Empty `OAUTH_GROUPS_ALLOWED` allows all authenticated users.
- GitHub requests `read:org` when groups or restriction are configured.
- GitHub derives organization values like `acme` and team values like `acme/platform`.

## Submission

CLI sends usage data to:

```http
POST /api/submit
Authorization: Bearer tt_your_token_here
Content-Type: application/json
```

Required top-level sections:

- `meta`: generated timestamp, CLI version, and date range.
- `summary`: aggregate token, cost, day, client, and model values.
- `years`: yearly summary values.
- `contributions`: daily totals, intensity, token breakdown, and client/model sources.

Optional sections:

- `device`: stable device ID and display name.
- `timeMetrics`: active time and session metrics.
- `mcpServers`: discovered MCP server names.
- `scanScope` and `provenance`: collection metadata.

Minimal sample:

```json
{
  "meta": {
    "generatedAt": "2026-12-18T10:30:00Z",
    "version": "1.0.0",
    "dateRange": {"start": "2026-12-01", "end": "2026-12-18"}
  },
  "device": {"id": "dev-example", "name": "CLI on Workstation"},
  "summary": {
    "totalTokens": 50000,
    "totalCost": 1.25,
    "totalDays": 18,
    "activeDays": 12,
    "averagePerDay": 4166.67,
    "maxCostInSingleDay": 0.42,
    "clients": ["claude"],
    "models": ["example-model"]
  },
  "years": [],
  "contributions": []
}
```

Success response:

```json
{
  "success": true,
  "submissionId": "sub_example",
  "username": "alice",
  "metrics": {
    "totalTokens": 50000,
    "totalCost": 1.25,
    "activeDays": 12,
    "sources": ["claude"]
  },
  "warnings": []
}
```

Validation errors return HTTP `400` with:

```json
{
  "error": "Submission validation failed",
  "details": ["contributions.0.date: Invalid date"]
}
```

`POST /api/submit` requires bearer authentication. Invalid JSON, invalid Pydantic models, and server validation errors return HTTP `400`.

The submission service validates date ranges and payload structure. Submission IDs are derived from username and device ID, so the same user/device submission is updated or merged rather than duplicated. Identical payloads return the existing response.

## Social and analytics endpoints

- `GET /api/leaderboard`: ranked users with period, sorting, search, pagination, and aggregate stats.
- `GET /api/leaderboard/user/{username}`: rank entry for one user.
- `GET /api/users/{username}`: public profile and contribution chart.
- `GET /api/users/{username}/devices`: devices associated with a user.
- `GET /api/users/{username}/devices/{deviceId}`: aggregated device contribution data.
- `GET /api/groups`: public and accessible groups.
- `GET /api/groups/{slug}`: group details.
- `POST /api/groups`: create a group.
- `GET /api/users/{username}/groups`: groups containing a user.

Leaderboard visibility can be restricted:

```dotenv
TOKSCALE_LEADERBOARD_ADMIN_ONLY=true
TOKSCALE_ADMIN_USERNAMES=alice,bob
```

## Account and data management

Authenticated users can manage:

- API tokens under `/api/settings/tokens`.
- Devices under `/api/settings/devices/{deviceId}`.
- Submitted data with `DELETE /api/settings/submitted-data`.
- Account data with `DELETE /api/settings/account`.

Account deletion removes submitted user data and associated account resources where implemented by the server.

## Data storage

Supported database providers:

- SQLite: default for local and container use.
- PostgreSQL: supported for shared/multi-instance deployments.

API state is stored in configured SQL database:

- API tokens and identities.
- Device and OAuth authorizations.
- Submission payloads and receipts.
- Groups and leaderboard data.

SQLite configuration:

```dotenv
TOKSCALE_DATABASE_URL=sqlite:////app/data/tokscale-api.db
```

PostgreSQL configuration:

```dotenv
TOKSCALE_DATABASE_URL=postgresql://tokscale:password@postgres:5432/tokscale
```

Legacy `postgres://` URLs are normalized to PostgreSQL with the bundled Psycopg driver. Unsupported SQLAlchemy providers fail during startup.

## Security and privacy

- API tokens start with `tt_` and must be transmitted over HTTPS.
- Browser authentication uses an `auth_token` cookie.
- OAuth uses PKCE, short-lived state, and one-time authorization callbacks.
- Keep the public origin and OAuth callback origin consistent.
- Submit only usage metadata and aggregates; do not submit chat/message content.
- Protect database credentials and API tokens through environment/secrets management.
- Back up persistent database volumes or database backups before upgrades or migrations.
- Run one process for SQLite. PostgreSQL is required for robust shared/multi-worker deployments.

## CLI configuration

CLI and server share `TOKSCALE_API_URL`:

```bash
export TOKSCALE_API_URL=https://api.example.com
bunx tokscale@latest login
bunx tokscale@latest submit
```

Container/headless CLI variables:

- `TOKSCALE_API_URL`: public API origin.
- `TOKSCALE_API_TOKEN`: existing token for non-interactive submission.
- `TOKSCALE_DEVICE_ID`: optional persistent device identifier.
- `TOKSCALE_DEVICE_NAME`: optional persistent device name.
- `TOKSCALE_CONFIG_DIR`: optional CLI config directory override.

CLI credential storage, device resolution, autosubmit scheduling, session scanning, and QR output are implemented by the upstream CLI/TUI, not this API server.

## OpenAPI

Generated FastAPI OpenAPI is available at:

- `/openapi.json`
- `/docs`

Static OpenAPI source: `tokscale-api.yaml`.

Implementation: `src/tokscale_api/`.
