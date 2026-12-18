# tokscale-api

[![Build](https://github.com/twsl/tokscale-api/actions/workflows/build.yaml/badge.svg)](https://github.com/twsl/tokscale-api/actions/workflows/build.yaml)
[![Documentation](https://github.com/twsl/tokscale-api/actions/workflows/docs.yaml/badge.svg)](https://github.com/twsl/tokscale-api/actions/workflows/docs.yaml)

<!--- [![PyPI - Package Version](https://img.shields.io/pypi/v/tokscale-api?logo=pypi&style=flat&color=orange)](https://pypi.org/project/tokscale-api/) -->
<!--- [![PyPI - Python Version](https://img.shields.io/pypi/pyversions/tokscale-api?logo=pypi&style=flat&color=blue)](https://pypi.org/project/tokscale-api/) -->

[![Docs with MkDocs](https://img.shields.io/badge/MkDocs-docs?style=flat&logo=materialformkdocs&logoColor=white&color=%23526CFE)](https://squidfunk.github.io/mkdocs-material/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![linting: ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json)](https://github.com/astral-sh/ty)
[![prek](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/j178/prek/master/docs/assets/badge-v0.json)](https://github.com/j178/prek)
[![security: bandit](https://img.shields.io/badge/security-bandit-yellow.svg)](https://github.com/PyCQA/bandit)
[![Semantic Versions](https://img.shields.io/badge/%20%20%F0%9F%93%A6%F0%9F%9A%80-semantic--versions-e10079.svg)](https://github.com/twsl/tokscale-api/releases)
[![Copier](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/copier-org/copier/master/img/badge/badge-grayscale-border.json)](https://github.com/copier-org/copier)
[![SPEC 0 — Minimum Supported Dependencies](https://img.shields.io/badge/SPEC-0-green?labelColor=%23004811&color=%235CA038)](https://scientific-python.org/specs/spec-0000/)
[![License](https://img.shields.io/badge/license-MIT-blue)](https://github.com/twsl/tokscale-api/blob/main/LICENSE)

A self-hosted social api for [tokscale](https://github.com/junhoyeo/tokscale) - Track token usage across AI coding agents from your terminal.

## Motivation

I wanted to track my token usage at work across AI coding agents in different Docker containers via the social feature of `tokscale`.
However, I didn't want to rely on the public API server, so I created this self-hosted API server.
Instead of just Github OAuth, I also added support for Generic OAuth, so you can use your preferred provider to log in.
I could have just added the OAuth support to `tokscale`, but I only noticed that the frontend [code](https://github.com/junhoyeo/tokscale/tree/main/packages/frontend) was available after I had already reversed and implemented the API server in Python.
Now it's a fun little toy project for `fastapi` and `nicegui` with OAuth support.

## Features

- Self-hosted API server for tracking token usage with `tokscale`
- Supports generic OAuth providers

## Installation

With `pip`:

```bash
python -m pip install tokscale-api
```

With [`uv`](https://docs.astral.sh/uv/):

```bash
uv add tokscale-api
```

## How to use it

By default, the `tokscale` CLI connects to `https://tokscale.ai`. Point it at a self-hosted server before logging in:

```bash
export TOKSCALE_API_URL="https://api.example.com"
bunx tokscale@latest login
bunx tokscale@latest submit
```

Set `TOKSCALE_API_URL` in the server's `.env` too, using the server's public HTTPS URL without a trailing slash:

```dotenv
TOKSCALE_API_URL=https://api.example.com
```

The URL must be accessible from both the server and CLI machines. For OAuth callbacks, register `https://api.example.com/oauth/callback` with the provider.

## Database

SQLite remains the default. Configure PostgreSQL with `TOKSCALE_DATABASE_URL`:

```dotenv
TOKSCALE_DATABASE_URL=postgresql://tokscale:password@localhost:5432/tokscale
```

Both `postgresql://` and legacy `postgres://` URLs are supported. PostgreSQL uses the bundled `psycopg` driver. Unsupported SQLAlchemy database providers fail fast during startup.

## Hosting

Copy `.env.example` to `.env` and configure your settings:

```bash
cp .env.example .env
```

### Enable GitHub OAuth

Create an OAuth App under GitHub **Settings > Developer settings > OAuth Apps**. Set its Homepage URL to your public `TOKSCALE_API_URL` and its Authorization callback URL to `TOKSCALE_API_URL/oauth/callback`. Add the app credentials to `.env`:

```dotenv
USE_GITHUB_OAUTH=true
OAUTH_CLIENT_ID=your_github_client_id
OAUTH_CLIENT_SECRET=your_github_client_secret
```

GitHub's OAuth endpoints and scopes are configured automatically.

### OAuth/OIDC groups and login restrictions

Aggregate provider claims into leaderboard Groups:

```dotenv
OAUTH_GROUPS_FIELD=groups
```

This claim may contain a string or string array. Dot paths such as `realm_access.roles` are supported. It does not restrict login.

Restrict login separately with a comma-separated allowlist:

```dotenv
OAUTH_GROUPS_ALLOWED=engineering,platform
```

`OAUTH_GROUPS_FIELD` identifies the claim used for both aggregation and restriction. Missing or unmatched claims deny login. Leave
`OAUTH_GROUPS_ALLOWED` unset to allow all authenticated users.

GitHub can derive both automatically:

```dotenv
USE_GITHUB_OAUTH=true
OAUTH_CLIENT_ID=your_github_client_id
OAUTH_CLIENT_SECRET=your_github_client_secret
OAUTH_GROUPS_FIELD=groups
OAUTH_GROUPS_ALLOWED=acme,acme/platform
```

GitHub requests `read:org` when group configuration is present. Active memberships become `acme` organization Groups and
`acme/platform` team Groups for leaderboard aggregation.

### Restrict the global leaderboard

Set `TOKSCALE_LEADERBOARD_ADMIN_ONLY=true` to hide the global leaderboard from non-admins. Configure administrator usernames as a comma-separated `TOKSCALE_ADMIN_USERNAMES` list. The restriction defaults to disabled and also protects the global leaderboard API endpoints.

Start the API server:

```bash
# Using the CLI
uv run tokscale-api

# Or with environment variables
TOKSCALE_HOST=0.0.0.0 TOKSCALE_PORT=3000 uv run tokscale-api
```

Or programmatically:

```python
import uvicorn
from tokscale_api.app import create_app

app = create_app()
uvicorn.run(app, host="127.0.0.1", port=3000)
```

## Docs

```bash
uv run mkdocs build -f ./mkdocs.yml -d ./_build/ --strict
```

## Update template

```bash
copier update --trust -A --vcs-ref=HEAD
```

## Credits

This project was generated with [![🚀 python project template.](https://img.shields.io/badge/python--project--template-%F0%9F%9A%80-brightgreen)](https://github.com/twsl/python-project-template)
