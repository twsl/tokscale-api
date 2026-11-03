"""E2E test fixtures for Copilot CLI integration tests."""

from collections.abc import Generator
import json
from pathlib import Path
import shutil
import socket
import threading
import time

import httpx2
import pytest
import uvicorn

from tokscale_api.app import create_app
from tokscale_api.core import Settings, UserIdentity

# Skip all tests in this module if bun is not installed
pytestmark = pytest.mark.skipif(shutil.which("bun") is None, reason="bun is not installed - required for e2e tests")


# Sample Copilot CLI OTEL data following the format from:
# https://github.com/junhoyeo/tokscale#data-sources
SAMPLE_COPILOT_OTEL_DATA = [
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
            "gen_ai.usage.reasoning.output_tokens": 0,
        },
    },
    {
        "type": "span",
        "name": "chat claude-opus-5",
        "attributes": {
            "gen_ai.operation.name": "chat",
            "gen_ai.response.model": "claude-opus-5",
            "gen_ai.conversation.id": "test-session-002",
            "gen_ai.usage.input_tokens": 3247,
            "gen_ai.usage.output_tokens": 1856,
            "gen_ai.usage.cache_read.input_tokens": 892,
            "gen_ai.usage.reasoning.output_tokens": 423,
        },
    },
]


def find_available_port() -> int:
    """Find an available port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        s.listen(1)
        port = s.getsockname()[1]
    return port


def create_copilot_otel_data(otel_dir: Path) -> Path:
    """Create sample Copilot CLI OTEL JSONL data file.

    Args:
        otel_dir: Directory to create OTEL files in (e.g., ~/.copilot/otel/)

    Returns:
        Path to the created JSONL file
    """
    otel_dir.mkdir(parents=True, exist_ok=True)

    # Create timestamped filename as recommended in docs
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    otel_file = otel_dir / f"copilot-otel-{timestamp}.jsonl"

    with otel_file.open("w") as f:
        for entry in SAMPLE_COPILOT_OTEL_DATA:
            f.write(json.dumps(entry) + "\n")

    return otel_file


@pytest.fixture
def test_user() -> UserIdentity:
    """Test user identity for bootstrap token."""
    return UserIdentity(username="test_e2e_user", avatar_url="https://example.com/test-avatar.png")


@pytest.fixture
def bootstrap_token() -> str:
    """Bootstrap token for authentication."""
    return "tt_e2e_test_token_12345"


@pytest.fixture
def api_server(
    bootstrap_token: str,
    test_user: UserIdentity,
) -> Generator[dict[str, int | str], None, None]:
    """Start local API server on random port.

    Yields:
        Dict with 'port' and 'url' keys
    """
    port = find_available_port()

    # Create settings with bootstrap token
    settings = Settings(
        verification_url=f"http://localhost:{port}/device",
        bootstrap_token=bootstrap_token,
        bootstrap_user=test_user,
        require_oauth=False,
    )

    # Create app with settings
    app = create_app(settings=settings)

    # Start uvicorn server in thread
    server = uvicorn.Server(
        config=uvicorn.Config(
            app=app,
            host="127.0.0.1",
            port=port,
            log_level="error",
        )
    )

    # Run server in background thread
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Wait for server to start
    server_url = f"http://localhost:{port}"
    max_retries = 30
    for i in range(max_retries):
        try:
            response = httpx2.get(f"{server_url}/docs", timeout=1.0)
            if response.status_code == 200:
                break
        except (httpx2.ConnectError, httpx2.ReadTimeout):
            if i < max_retries - 1:
                time.sleep(0.5)
            else:
                raise RuntimeError(f"Server failed to start after {max_retries} retries") from None

    yield {
        "port": port,
        "url": server_url,
    }

    # Cleanup: shutdown server
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def home_dir(tmp_path: Path) -> Path:
    """Create temporary home directory.

    Returns:
        Path to temporary home directory
    """
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return home


@pytest.fixture
def copilot_data_dir(home_dir: Path) -> Path:
    """Create Copilot OTEL data directory with sample data.

    Returns:
        Path to the Copilot OTEL directory
    """
    copilot_dir = home_dir / ".copilot" / "otel"
    create_copilot_otel_data(copilot_dir)
    return copilot_dir


@pytest.fixture
def tokscale_config_dir(home_dir: Path) -> Path:
    """Create Tokscale config directory.

    Returns:
        Path to Tokscale config directory
    """
    config_dir = home_dir / ".config" / "tokscale"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir
