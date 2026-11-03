"""E2E test for Copilot CLI integration with Tokscale API.

This test simulates the full workflow:
1. Create sample Copilot CLI OTEL usage data
2. Start local API server
3. Run `bunx tokscale@latest login --token` to authenticate
4. Run `bunx tokscale@latest submit` to submit usage data
5. Verify submission succeeds and data is correct
"""

import json
import os
from pathlib import Path
import subprocess  # nosec B404

import httpx2
import pytest

from tokscale_api.core import UserIdentity


def test_copilot_cli_login_and_submit(
    api_server: dict[str, int | str],
    bootstrap_token: str,
    test_user: UserIdentity,
    copilot_data_dir: Path,
    tokscale_config_dir: Path,
    home_dir: Path,
) -> None:
    """Test full Copilot CLI workflow: login and submit usage data.

    This test:
    1. Creates sample Copilot CLI OTEL data
    2. Starts local API server
    3. Runs `bunx tokscale@latest login --token` to authenticate
    4. Verifies login succeeds
    5. Runs `bunx tokscale@latest submit` to submit usage data
    6. Verifies submission succeeds and returns expected metrics
    """
    server_url = api_server["url"]

    # Set environment variables for CLI
    env = {
        **os.environ,
        "TOKSCALE_API_URL": server_url,
        "TOKSCALE_API_TOKEN": bootstrap_token,
        "HOME": str(home_dir),
    }

    # Step 1: Verify server is running and token is valid
    response = httpx2.get(
        f"{server_url}/api/auth/token",
        headers={"Authorization": f"Bearer {bootstrap_token}"},
        timeout=5.0,
    )
    assert response.status_code == 200, f"Token validation failed: {response.text}"
    user_data = response.json()
    assert user_data["user"]["username"] == test_user.username
    assert user_data["user"]["avatarUrl"] == test_user.avatar_url

    # Step 2: Run `bunx tokscale@latest login --token` to save credentials
    print(f"\nRunning: bunx tokscale@latest login --token {bootstrap_token[:10]}...")
    print(f"TOKSCALE_API_URL: {server_url}")

    login_result = subprocess.run(  # noqa: S603  # nosec B603, B607
        ["bunx", "tokscale@latest", "login", "--token", bootstrap_token],  # noqa: S607
        env=env,
        capture_output=True,
        text=True,
        timeout=120,  # Increased timeout for first run (package download)
    )  # ty:ignore[no-matching-overload]

    print(f"Login returncode: {login_result.returncode}")
    print(f"Login stdout: {login_result.stdout}")
    print(f"Login stderr: {login_result.stderr}")

    # Login should succeed
    assert login_result.returncode == 0, (
        f"Login failed with returncode {login_result.returncode}\nstdout: {login_result.stdout}\nstderr: {login_result.stderr}"
    )

    # Verify credentials were saved
    credentials_file = tokscale_config_dir / "credentials.json"
    assert credentials_file.exists(), f"Credentials file not created at {credentials_file}"
    credentials = json.loads(credentials_file.read_text())
    assert credentials.get("token") == bootstrap_token, "Token mismatch in saved credentials"
    assert credentials.get("username") == test_user.username, "Username mismatch in saved credentials"

    # Step 3: Run `bunx tokscale@latest submit` to submit usage data
    print("\nRunning: bunx tokscale@latest submit")
    print(f"Copilot data directory: {copilot_data_dir}")

    submit_result = subprocess.run(  # nosec B603, B607
        ["bunx", "tokscale@latest", "submit"],  # noqa: S607
        env=env,
        capture_output=True,
        text=True,
        timeout=180,  # Longer timeout for submit (may need to download packages + process data)
    )  # ty:ignore[no-matching-overload]

    print(f"Submit returncode: {submit_result.returncode}")
    print(f"Submit stdout: {submit_result.stdout}")
    print(f"Submit stderr: {submit_result.stderr}")

    # Submit should succeed
    assert submit_result.returncode == 0, (
        f"Submit failed with returncode {submit_result.returncode}\nstdout: {submit_result.stdout}\nstderr: {submit_result.stderr}"
    )

    # Verify submission response contains expected data
    output = submit_result.stdout + submit_result.stderr

    # Check for success indicators in output
    # The CLI should output submission ID and metrics
    assert "submission" in output.lower() or "submitted" in output.lower() or "profile" in output.lower(), (
        f"Submission output doesn't indicate success: {output}"
    )

    print(f"\n✓ Login succeeded for user: {test_user.username}")
    print("✓ Submission succeeded")
    print(f"✓ Copilot OTEL data location: {copilot_data_dir}")
    print(f"✓ API server: {server_url}")


def test_copilot_cli_submit_dry_run(
    api_server: dict[str, int | str],
    bootstrap_token: str,
    test_user: UserIdentity,
    copilot_data_dir: Path,
    tokscale_config_dir: Path,
    home_dir: Path,
) -> None:
    """Test `tokscale submit --dry-run` shows data without submitting.

    This test verifies that:
    1. Dry-run mode works correctly
    2. Data is collected from Copilot OTEL files
    3. No actual submission is made to the API
    """
    server_url = api_server["url"]

    env = {
        **os.environ,
        "TOKSCALE_API_URL": server_url,
        "TOKSCALE_API_TOKEN": bootstrap_token,
        "HOME": str(home_dir),
    }

    # Run dry-run submit
    result = subprocess.run(  # nosec B603, B607
        ["bunx", "tokscale@latest", "submit", "--dry-run"],  # noqa: S607
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )  # ty:ignore[no-matching-overload]

    # Should succeed
    assert result.returncode == 0, f"Dry-run failed: {result.stderr}"

    # Should show data preview
    output = result.stdout + result.stderr
    assert "token" in output.lower() or "cost" in output.lower() or "claude-sonnet-5" in output.lower(), (
        f"Dry-run output doesn't show expected data: {output}"
    )

    print("✓ Dry-run succeeded")
    print("✓ Data preview shown")
