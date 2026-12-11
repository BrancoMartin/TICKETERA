"""The production compose file keeps what the application needs (FR-060, FR-119, FR-120)."""

from __future__ import annotations

import asyncio
import shlex

import pytest
import yaml
from conftest import REPO_ROOT
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware


@pytest.fixture(scope="module")
def services() -> dict:
    text = (REPO_ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["services"]


def _uvicorn_args(services) -> list[str]:
    command = services["backend"]["command"][-1]
    return shlex.split(command.split("&&")[-1])


@pytest.mark.parametrize(
    ("forwarded_for", "expected"),
    [("203.0.113.7", "203.0.113.7"), ("198.51.100.1, 203.0.113.7", "203.0.113.7")],
)
def test_requests_behind_the_proxy_keep_the_client_address(services, forwarded_for, expected):
    """Without it every buyer would share the proxy address and its rate limit."""
    args = _uvicorn_args(services)
    trusted = args[args.index("--forwarded-allow-ips") + 1]
    seen = {}

    async def app(scope, receive, send) -> None:
        seen["client"] = scope["client"][0]

    scope = {
        "type": "http",
        "scheme": "http",
        "client": ("172.18.0.5", 40000),
        "headers": [(b"x-forwarded-for", forwarded_for.encode()), (b"x-forwarded-proto", b"https")],
    }
    asyncio.run(ProxyHeadersMiddleware(app, trusted_hosts=trusted)(scope, None, None))
    assert seen["client"] == expected


def test_the_worker_runs_with_the_configuration_of_the_api(services):
    """Without it no ticket email leaves and no reservation is released."""
    worker, backend = services["worker"], services["backend"]
    assert worker["command"] == ["python", "-m", "src.jobs.worker"]
    assert worker["working_dir"] == "/app/backend"
    assert worker["environment"] == backend["environment"]
    assert worker["build"] == backend["build"]
    assert worker["restart"] == "always"
    # The migrations run when the API starts.
    assert worker["depends_on"]["backend"]["condition"] == "service_healthy"


def test_every_setting_can_be_configured_in_production(services):
    from src.config import Settings

    fixed = {"APP_NAME", "APP_VERSION"}
    assert set(services["backend"]["environment"]) == set(Settings.model_fields) - fixed


def test_local_credentials_never_reach_an_image():
    """The images are built from the repository root, where only this file applies."""
    ignored = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert {"**/.env", "**/.env.*"} <= set(ignored)


def test_backend_port_is_not_published(services):
    """The forwarded address is trusted only because the proxy is the single way in."""
    assert "ports" not in services["backend"]
