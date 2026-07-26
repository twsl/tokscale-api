# Tokscale Social Feature - API Documentation

## Overview

The Tokscale social feature enables users to share their AI token usage data with the Tokscale platform, creating a social analytics experience where developers can:

- Track their AI usage across multiple devices and clients
- Compare usage patterns with the community
- Generate "Wrapped" year-in-review summaries
- Contribute to anonymized aggregate statistics

## Architecture

### Authentication Flow

Tokscale supports two authentication methods:

#### 1. Device Flow (OAuth 2.0)

Used for interactive CLI sessions where the user can open a browser:

```
┌─────────┐                    ┌──────────┐                 ┌──────────┐
│  CLI    │                    │  API     │                 │  Browser │
└────┬────┘                    └────┬─────┘                 └────┬─────┘
     │                              │                            │
     │ POST /api/auth/device        │                            │
     │ {deviceName: "CLI on Mac"}   │                            │
     │─────────────────────────────>│                            │
     │                              │                            │
     │ {deviceCode, userCode,       │                            │
     │  verificationUrl, interval}  │                            │
     │<─────────────────────────────│                            │
     │                              │                            │
     │ Opens browser to verificationUrl                         │
     │──────────────────────────────────────────────────────────>│
     │                              │                            │
     │                              │ User enters userCode       │
     │                              │<───────────────────────────│
     │                              │                            │
     │ POST /api/auth/device/poll   │                            │
     │ {deviceCode}                 │                            │
     │─────────────────────────────>│                            │
     │                              │                            │
     │ {status: "pending"}          │                            │
     │<─────────────────────────────│                            │
     │                              │                            │
     │ ... poll every `interval` seconds ...                     │
     │                              │                            │
     │ POST /api/auth/device/poll   │                            │
     │ {deviceCode}                 │                            │
     │─────────────────────────────>│                            │
     │                              │                            │
     │ {status: "complete",         │                            │
     │  token: "tt_...",            │                            │
     │  user: {username, avatarUrl}}│                            │
     │<─────────────────────────────│                            │
     │                              │                            │
     │ Stores credentials locally   │                            │
     │                              │                            │
```

**Implementation**: `crates/tokscale-cli/src/auth.rs:login()`

#### 2. API Token Authentication

Used for automation, CI/CD, or when the user already has a token:

```bash
# Option 1: Environment variable
export TOKSCALE_API_TOKEN="tt_your_token_here"

# Option 2: Login with existing token
tokscale login --token tt_your_token_here

# Option 3: Stored credentials (from previous login)
# Automatically loaded from ~/.config/tokscale/credentials.json
```

**Implementation**: `crates/tokscale-cli/src/auth.rs:resolve_api_token()`

### Token Storage

Credentials are stored in `~/.config/tokscale/credentials.json`:

```json
{
  "token": "tt_abc123...",
  "username": "alice",
  "avatarUrl": "https://avatars.githubusercontent.com/u/12345",
  "createdAt": "2024-01-15T10:30:00Z"
}
```

**Security**:

- File permissions set to `0600` (owner read/write only) on Unix systems
- Tokens are never logged or displayed in plain text (except via `tokscale qr --yes`)
- Environment variable `TOKSCALE_API_TOKEN` takes precedence over stored credentials

**Implementation**: `crates/tokscale-cli/src/auth.rs:save_credentials()`, `load_credentials()`

### Device Identification

Each device submitting data has a unique identifier for multi-device tracking:

```json
{
  "id": "dev_abc123-def456-ghi789",
  "name": "CLI on MacBook-Pro"
}
```

**Device ID Resolution**:

1. `TOKSCALE_DEVICE_ID` environment variable (if set)
2. `~/.config/tokscale/device.json` (if exists)
3. Auto-generated as `dev_<uuid>` and persisted

**Device Name Resolution**:

1. `TOKSCALE_DEVICE_NAME` environment variable (if set)
2. Stored device name from `device.json`
3. Auto-generated as `"CLI on <hostname>"`

**Implementation**: `crates/tokscale-cli/src/device.rs:resolve_submit_device()`

## API Endpoints

### 1. POST /api/auth/device

Initialize device authorization flow.

**Request**:

```json
{
  "deviceName": "CLI on MacBook-Pro"
}
```

**Response**:

```json
{
  "deviceCode": "dc_abc123def456",
  "userCode": "ABCD-EFGH",
  "verificationUrl": "https://tokscale.ai/device",
  "expiresIn": 1800,
  "interval": 5
}
```

**CLI Command**: `tokscale login`

**Implementation**: `crates/tokscale-cli/src/auth.rs:login()`

---

### 2. POST /api/auth/device/poll

Poll for device authorization completion.

**Request**:

```json
{
  "deviceCode": "dc_abc123def456"
}
```

**Response (pending)**:

```json
{
  "status": "pending"
}
```

**Response (complete)**:

```json
{
  "status": "complete",
  "token": "tt_xyz789abc",
  "user": {
    "username": "alice",
    "avatarUrl": "https://avatars.githubusercontent.com/u/12345"
  }
}
```

**Response (expired)**:

```json
{
  "status": "expired",
  "error": "Device code expired"
}
```

**Polling Strategy**:

- Poll every `interval` seconds (typically 5s)
- Maximum attempts: 180 (15 minutes total)
- Display progress dots (`.`) to user
- Display error markers (`!`) on network errors

**Implementation**: `crates/tokscale-cli/src/auth.rs:login()`

---

### 3. GET /api/auth/token

Validate an API token.

**Headers**:

```
Authorization: Bearer tt_xyz789abc
```

**Response**:

```json
{
  "user": {
    "username": "alice",
    "avatarUrl": "https://avatars.githubusercontent.com/u/12345"
  }
}
```

**CLI Command**: `tokscale login --token tt_xyz789abc`

**Implementation**: `crates/tokscale-cli/src/auth.rs:login_with_token()`

---

### 4. POST /api/submit

Submit usage data to the Tokscale platform.

**Headers**:

```
Authorization: Bearer tt_xyz789abc
Content-Type: application/json
```

**Request Body**:

```json
{
  "meta": {
    "generatedAt": "2024-01-15T10:30:00Z",
    "version": "1.2.0",
    "dateRange": {
      "start": "2024-01-01",
      "end": "2024-01-15"
    }
  },
  "device": {
    "id": "dev_abc123-def456-ghi789",
    "name": "CLI on MacBook-Pro"
  },
  "summary": {
    "totalTokens": 15000000,
    "totalCost": 45.67,
    "totalDays": 30,
    "activeDays": 22,
    "averagePerDay": 681818.18,
    "maxCostInSingleDay": 12.5,
    "clients": ["claude", "cursor"],
    "models": ["claude-3-5-sonnet-20241022", "gpt-4o"]
  },
  "years": [
    {
      "year": "2024",
      "totalTokens": 15000000,
      "totalCost": 45.67,
      "range": {
        "start": "2024-01-01",
        "end": "2024-01-15"
      }
    }
  ],
  "contributions": [
    {
      "date": "2024-01-15",
      "totals": {
        "tokens": 50000,
        "cost": 1.5,
        "messages": 42
      },
      "intensity": 128,
      "tokenBreakdown": {
        "input": 30000,
        "output": 20000,
        "cacheRead": 5000,
        "cacheWrite": 3000,
        "reasoning": 10000
      },
      "clients": [
        {
          "client": "claude",
          "modelId": "claude-3-5-sonnet-20241022",
          "providerId": "anthropic",
          "tokens": {
            "input": 30000,
            "output": 20000,
            "cacheRead": 5000,
            "cacheWrite": 3000,
            "reasoning": 10000
          },
          "cost": 0.75,
          "messages": 21
        }
      ],
      "activeTimeMs": 3600000
    }
  ],
  "timeMetrics": {
    "totalActiveTimeMs": 7200000,
    "longestContinuousMs": 1800000,
    "maxConcurrentSessions": 3,
    "sessionCount": 15
  },
  "mcpServers": ["filesystem", "github", "postgres"]
}
```

**Response (success)**:

```json
{
  "submissionId": "sub_abc123def456",
  "username": "alice",
  "metrics": {
    "totalTokens": 15000000,
    "totalCost": 45.67,
    "activeDays": 22,
    "sources": ["claude", "cursor"]
  },
  "warnings": []
}
```

**Response (validation warnings)**:

```json
{
  "submissionId": "sub_abc123def456",
  "username": "alice",
  "metrics": {
    "totalTokens": 15000000,
    "totalCost": 45.67,
    "activeDays": 22
  },
  "warnings": ["Some entries had cost without token attribution"]
}
```

**Response (error)**:

```json
{
  "error": "Submission validation failed",
  "details": [
    "Row 42: Cost submitted without tokens for model 'unknown-model'",
    "Date range is invalid: end date is before start date"
  ]
}
```

**CLI Command**: `tokscale submit [--dry-run]`

**Implementation**: `crates/tokscale-cli/src/main.rs:run_submit_command()`

---

## Data Flow

### Submission Process

```
┌─────────────────────────────────────────────────────────────────┐
│                         tokscale submit                          │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Check Authentication │
                    │  (resolve_api_token)  │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │   Not logged in?     │───> Exit with error
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Sync Cursor Usage   │ (if cursor client & logged in)
                    │  (optional)          │
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Scan Local Sessions │
                    │  (generate_graph)    │
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Build Payload       │
                    │  (to_ts_token_       │
                    │   contribution_data) │
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Dry run?            │───> Display & exit
                    └──────────┬───────────┘
                               │ No
                               ▼
                    ┌──────────────────────┐
                    │  POST /api/submit    │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │  Success?            │───> Display profile link
                    └──────────┬───────────┘     Warm TUI cache
                               │ No
                               ▼
                         Display error & exit
```

### Data Collection

The submission payload is built from local session data:

1. **Session Scanning**: Parse conversation logs from supported AI clients
   - Claude Desktop: `~/Library/Application Support/Claude/`
   - Cursor: `~/.cursor/` + API sync
   - GitHub Copilot: `~/.config/github-copilot/`
   - And others...

2. **Token Attribution**: Extract token counts from API responses stored in sessions
   - Input tokens (prompts)
   - Output tokens (completions)
   - Cache read/write tokens (prompt caching)
   - Reasoning tokens (o1 models)

3. **Cost Calculation**: Apply pricing models to token counts
   - Model-specific pricing (per-million-token rates)
   - Provider-specific pricing (OpenRouter, etc.)
   - Custom pricing overrides

4. **Aggregation**: Group by date, client, model
   - Daily contributions with intensity levels
   - Yearly summaries
   - Time-based metrics (session duration, concurrency)

**Implementation**: `crates/tokscale-core/src/lib.rs:generate_graph()`

---

## Client-Side Validation

Before submission, the CLI performs client-side validation:

### 1. Tokenless Cost Rows

Rows with cost but zero tokens are dropped (except legacy Cursor `premium-tool-call`):

```rust
// Cursor's pre-2025-05 exports include premium-tool-call rows with cost but no tokens
fn is_legacy_tokenless_cursor_row(client: &ClientContribution) -> bool {
    client.client == "cursor"
        && client.model_id == "premium-tool-call"
        && client_token_total(&client.tokens) == 0
}
```

**Implementation**: `crates/tokscale-cli/src/main.rs:exclude_tokenless_cost_contributions()`

### 2. Date Range Validation

The CLI preserves local-calendar contributions to avoid UTC capping issues for users east of UTC.

**Reference**: Issues #318 and #360

---

## Autosubmit Feature

Periodic automated submissions for continuous tracking.

### Commands

```bash
# Enable autosubmit with default schedule (daily)
tokscale autosubmit enable

# Enable with custom interval (hours)
tokscale autosubmit enable --interval 12

# Show autosubmit status
tokscale autosubmit status

# Disable autosubmit
tokscale autosubmit disable

# Run submission immediately (for testing)
tokscale autosubmit run
```

### Implementation

- Configuration stored in `~/.config/tokscale/autosubmit.json`
- Background process spawned via system scheduler (launchd, systemd, cron)
- Error logging and retry logic
- Respects `TOKSCALE_API_TOKEN` for non-interactive auth

**Implementation**: `crates/tokscale-cli/src/commands/autosubmit.rs`

---

## Error Handling

### Authentication Errors

| Error                         | Cause                                 | Resolution                                       |
| ----------------------------- | ------------------------------------- | ------------------------------------------------ |
| `Not logged in`               | No token in env or stored credentials | Run `tokscale login` or set `TOKSCALE_API_TOKEN` |
| `Invalid API token`           | Token expired or revoked              | Re-login to obtain new token                     |
| `API token validation failed` | Network error or server issue         | Check network connectivity                       |

### Submission Errors

| Error                           | Cause                      | Resolution                                |
| ------------------------------- | -------------------------- | ----------------------------------------- |
| `Submission validation failed`  | Invalid data in payload    | Check `details` array for specific issues |
| `Cost submitted without tokens` | Token attribution missing  | Verify session data includes token counts |
| `Date range is invalid`         | End date before start date | Check date filter arguments               |

### Network Errors

- Connection failures: Display error and exit (non-zero status)
- Timeout: 30-second timeout for all HTTP requests
- Retry: No automatic retry (user must re-run command)

---

## Security Considerations

### Token Security

- **Never log tokens**: Tokens are never written to logs or displayed (except QR)
- **File permissions**: Credentials file has `0600` permissions on Unix
- **Environment precedence**: `TOKSCALE_API_TOKEN` takes precedence over stored credentials
- **QR code warning**: `tokscale qr` requires explicit confirmation (`--yes` flag for scripts)

### Data Privacy

- **Local-first**: All session data remains local until explicitly submitted
- **Opt-in**: Submission requires explicit `tokscale submit` command
- **Device tracking**: Device IDs allow users to identify submission sources
- **No message content**: Only metadata (tokens, cost, timestamps) is submitted

### QR Code Security

The `tokscale qr` command displays a warning before rendering:

```
⚠  This will render your API token as a QR code on screen.
Anyone who can see your terminal (screen share, recording, camera)
can scan it and gain full access to your tokscale account.

Continue? [y/N]
```

**Implementation**: `crates/tokscale-cli/src/auth.rs:show_qr()`

---

## Environment Variables

| Variable               | Description                  | Default               |
| ---------------------- | ---------------------------- | --------------------- |
| `TOKSCALE_API_TOKEN`   | API token for authentication | None                  |
| `TOKSCALE_API_URL`     | API base URL override        | `https://tokscale.ai` |
| `TOKSCALE_DEVICE_ID`   | Device identifier override   | Auto-generated        |
| `TOKSCALE_DEVICE_NAME` | Device name override         | `"CLI on <hostname>"` |

### OAuth

Tokscale supports any OAuth server with an authorization endpoint, token endpoint, and user-info endpoint. Configure a generic
provider with:

```bash
export TOKSCALE_API_URL="https://api.example.com"
export OAUTH_CLIENT_ID="your-client-id"
export OAUTH_CLIENT_SECRET="your-client-secret"
export OAUTH_AUTHORIZATION_URL="https://issuer.example/authorize"
export OAUTH_TOKEN_URL="https://issuer.example/token"
export OAUTH_USERINFO_URL="https://issuer.example/userinfo"
```

The default requested scopes are `openid profile email`. Override them with `OAUTH_SCOPES` when needed. User-info fields default to
`sub` for the username and `picture` for the avatar URL; override them with `OAUTH_USERNAME_FIELD` and `OAUTH_AVATAR_URL_FIELD`.

Register this callback URL with the provider:

```
https://api.example.com/oauth/callback
```

### GitHub OAuth

Set `use_github_oauth=true` to use GitHub's authorization, token, and user-info URLs automatically. Only the generic client
credentials are required:

```bash
export TOKSCALE_API_URL="https://api.example.com"
export use_github_oauth=true
export OAUTH_CLIENT_ID="your-github-oauth-client-id"
export OAUTH_CLIENT_SECRET="your-github-oauth-client-secret"
```

Register `https://api.example.com/oauth/callback` as the GitHub OAuth App callback URL.

When OAuth is configured, `POST /api/auth/device` returns a verification URL containing the short-lived user code. The browser route
creates an authorization-code flow with PKCE and an opaque, one-time CSRF state value. The callback exchanges the provider code,
fetches the provider profile, and authorizes the pending device. The CLI receives its `tt_` token only from a subsequent
`POST /api/auth/device/poll` response.

OAuth state and device authorizations are process-local in this initial implementation. Run a single API process; use a shared
persistent store before deploying multiple workers or relying on authorization state across restarts.

---

## CLI Commands Reference

| Command                          | Description                        | API Endpoint                                            |
| -------------------------------- | ---------------------------------- | ------------------------------------------------------- |
| `tokscale login`                 | Authenticate via device flow       | `POST /api/auth/device`<br>`POST /api/auth/device/poll` |
| `tokscale login --token <token>` | Authenticate with existing token   | `GET /api/auth/token`                                   |
| `tokscale logout`                | Remove stored credentials          | N/A (local operation)                                   |
| `tokscale whoami`                | Show current user                  | N/A (local operation)                                   |
| `tokscale qr`                    | Display token as QR code           | N/A (local operation)                                   |
| `tokscale submit`                | Submit usage data                  | `POST /api/submit`                                      |
| `tokscale submit --dry-run`      | Preview submission without sending | N/A (local operation)                                   |
| `tokscale autosubmit enable`     | Enable periodic submissions        | `POST /api/submit` (scheduled)                          |
| `tokscale autosubmit status`     | Show autosubmit configuration      | N/A (local operation)                                   |
| `tokscale autosubmit disable`    | Disable periodic submissions       | N/A (local operation)                                   |

---

## OpenAPI Specification

The complete OpenAPI 3.1 specification is available at:

- **File**: `docs/api/tokscale-api.yaml`
- **Format**: YAML
- **Version**: 1.0.0

The specification includes:

- All endpoint definitions
- Request/response schemas
- Authentication schemes
- Error response formats
- Examples for all data structures

---

## Implementation References

| Component         | File                                             | Key Functions                                             |
| ----------------- | ------------------------------------------------ | --------------------------------------------------------- |
| Authentication    | `crates/tokscale-cli/src/auth.rs`                | `login()`, `login_with_token()`, `resolve_api_token()`    |
| Device Management | `crates/tokscale-cli/src/device.rs`              | `resolve_submit_device()`                                 |
| Submission        | `crates/tokscale-cli/src/main.rs`                | `run_submit_command()`, `to_ts_token_contribution_data()` |
| Autosubmit        | `crates/tokscale-cli/src/commands/autosubmit.rs` | `enable()`, `disable()`, `status()`                       |
| Data Collection   | `crates/tokscale-core/src/lib.rs`                | `generate_graph()`                                        |
| Token Storage     | `crates/tokscale-cli/src/auth.rs`                | `save_credentials()`, `load_credentials()`                |

---

## Future Enhancements

Potential improvements to the social feature:

1. **Team/Organization Support**: Shared usage dashboards for teams
2. **Leaderboards**: Community rankings (opt-in)
3. **Achievements**: Gamification elements (milestones, streaks)
4. **API for Third-Party Integrations**: Webhook notifications, custom dashboards
5. **Granular Privacy Controls**: Per-client opt-out, anonymization options
6. **Historical Data Import**: Bulk upload of historical usage data
