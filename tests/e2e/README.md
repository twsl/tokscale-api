# E2E Tests

This directory contains end-to-end tests for the Tokscale API that test the full workflow with real CLI tools.

## Test Files

### `test_copilot_cli_integration.py`

Tests the complete Copilot CLI integration workflow:

1. **`test_copilot_cli_login_and_submit`**
   - Creates sample Copilot CLI OTEL usage data
   - Starts local API server on random port
   - Runs `bunx tokscale@latest login --token` to authenticate
   - Verifies credentials are saved correctly
   - Runs `bunx tokscale@latest submit` to submit usage data
   - Verifies submission succeeds with correct metrics

2. **`test_copilot_cli_submit_dry_run`**
   - Tests `--dry-run` mode shows data without submitting
   - Verifies data is collected from Copilot OTEL files

## Prerequisites

- **Bun**: Required to run `bunx tokscale@latest` commands
  - Tests will be automatically skipped if bun is not installed
  - Install: `curl -fsSL https://bun.sh/install | bash`

## Running Tests

```bash
# Run all e2e tests
uv run pytest tests/e2e/ -v

# Run specific test
uv run pytest tests/e2e/test_copilot_cli_integration.py::test_copilot_cli_login_and_submit -v

# Run with output
uv run pytest tests/e2e/ -v -s
```

## Test Architecture

### Test Structure

```
tests/e2e/
├── conftest.py                    # Shared fixtures and helper functions
│   ├── test_user                  # Test user identity
│   ├── bootstrap_token            # Authentication token
│   ├── api_server                 # Local API server fixture
│   ├── home_dir                   # Temporary home directory (uses tmp_path)
│   ├── copilot_data_dir           # Copilot OTEL data directory
│   └── tokscale_config_dir        # Tokscale config directory
├── test_copilot_cli_integration.py # Test cases
│   ├── test_copilot_cli_login_and_submit()
│   └── test_copilot_cli_submit_dry_run()
└── README.md                      # This file
```

### Fixtures

All fixtures are defined in `conftest.py` and are automatically available to all test files in the `tests/e2e/` directory.

- **`test_user`**: Test user identity for bootstrap token
- **`bootstrap_token`**: Bootstrap token for authentication (`tt_e2e_test_token_12345`)
- **`api_server`**: Starts local uvicorn server on random port (runs in thread, not subprocess)
- **`home_dir`**: Temporary home directory using pytest's `tmp_path` fixture
- **`copilot_data_dir`**: Creates sample Copilot OTEL data at `~/.copilot/otel/`
- **`tokscale_config_dir`**: Tokscale config directory (`~/.config/tokscale/`)

### Sample Data

The tests create sample Copilot CLI OTEL data following the format from:
https://github.com/junhoyeo/tokscale#data-sources

```json
{
  "type": "span",
  "name": "chat claude-sonnet-5",
  "attributes": {
    "gen_ai.operation.name": "chat",
    "gen_ai.response.model": "claude-sonnet-5",
    "gen_ai.conversation.id": "test-session-001",
    "gen_ai.usage.input_tokens": 1523,
    "gen_ai.usage.output_tokens": 892,
    "gen_ai.usage.cache_read.input_tokens": 1247,
    "gen_ai.usage.reasoning.output_tokens": 0
  }
}
```

## Test Output Example

```
✓ Login succeeded for user: test_e2e_user
✓ Submission succeeded
✓ Copilot OTEL data location: /tmp/pytest-of-root/pytest-2/test_copilot_cli_login_and_sub0/home/.copilot/otel
✓ API server: http://localhost:58729

Data submitted:
  Date range: 2026-07-26 to 2026-07-26
  Active days: 1
  Total tokens: 5,801
  Total cost: $0.04
  Clients: copilot
  Models: 2 models
```

## Troubleshooting

### Tests are skipped

If tests are skipped with "bun is not installed", ensure bun is available:

```bash
which bun
# Should return: /usr/local/bin/bun or similar
```

### Port conflicts

The tests automatically find available ports using `socket.bind(("", 0))`, so port conflicts should not occur.

### Server startup failures

The API server now runs in a background thread within the same process, making it faster and more reliable than subprocess-based approaches. If the server fails to start, check the test output for error messages.

## Adding New E2E Tests

1. Create a new test file in `tests/e2e/` (e.g., `test_new_feature.py`)
2. Use the existing fixtures from `conftest.py` - they're automatically available
3. Follow the same pattern:
   - Set up environment variables
   - Create test data
   - Run CLI commands
   - Verify results
4. Add skip marker if bun is required:

```python
pytestmark = pytest.mark.skipif(
    shutil.which("bun") is None,
    reason="bun is not installed - required for e2e tests"
)
```
