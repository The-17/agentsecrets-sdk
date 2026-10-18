"""Secret provisioning never puts a value on a command line.

Locks the SDK/CLI contract for ``set_secret``, ``set_secret_from_command``, and
``generate_secret``:

* the value travels on stdin (``--stdin``), never as an argv element
* ``--output json`` is always requested, and the envelope is parsed
* only ``StoredMeta`` comes back — the value never returns
* an unexpected CLI shape raises ``CLIError`` instead of being tolerated
"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from agentsecrets import AgentSecrets, AsyncAgentSecrets
from agentsecrets._cli import CLIResult
from agentsecrets.errors import CLIError
from agentsecrets.models import StoredMeta

ENVELOPE = {
    "status": "stored",
    "secrets": [
        {
            "key_name": "STRIPE_SECRET_KEY",
            "environment": "development",
            "length": 12,
            "fingerprint": "abc123def456",
        }
    ],
}

SECRET_VALUE = "sk_live_do_not_leak"


def _result(stdout: str | None = None) -> CLIResult:
    return CLIResult(exit_code=0, stdout=stdout or json.dumps(ENVELOPE), stderr="")


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep constructor env-driven switching from shelling out."""
    monkeypatch.delenv("AGENTSECRETS_ENV", raising=False)
    monkeypatch.delenv("AS_ENV", raising=False)


class TestSetSecret:
    """``set_secret`` hands the value to stdin and returns metadata only."""

    @patch("agentsecrets._cli.run")
    def test_value_never_on_argv(self, mock_run) -> None:
        mock_run.return_value = _result()

        meta = AgentSecrets().set_secret("STRIPE_SECRET_KEY", SECRET_VALUE)

        assert meta == StoredMeta(
            key_name="STRIPE_SECRET_KEY",
            environment="development",
            length=12,
            fingerprint="abc123def456",
        )
        args = mock_run.call_args.args
        assert SECRET_VALUE not in args
        assert args[:4] == ("secrets", "set", "STRIPE_SECRET_KEY", "--stdin")
        assert args[-2:] == ("--output", "json")
        assert mock_run.call_args.kwargs["input"] == SECRET_VALUE + "\n"

    @patch("agentsecrets._cli.run")
    def test_environment_flag(self, mock_run) -> None:
        mock_run.return_value = _result()

        AgentSecrets().set_secret("K", "v", environment="production")

        args = mock_run.call_args.args
        assert "--env" in args
        assert args[args.index("--env") + 1] == "production"

    @patch("agentsecrets._cli.run")
    def test_non_json_output_raises(self, mock_run) -> None:
        mock_run.return_value = _result(stdout="Set K\n")

        with pytest.raises(CLIError):
            AgentSecrets().set_secret("K", "v")

    @patch("agentsecrets._cli.run")
    def test_missing_metadata_raises(self, mock_run) -> None:
        mock_run.return_value = _result(stdout=json.dumps({"status": "stored", "secrets": []}))

        with pytest.raises(CLIError):
            AgentSecrets().set_secret("K", "v")

    @patch("agentsecrets._cli.run")
    async def test_async_set_secret(self, mock_run) -> None:
        mock_run.return_value = _result()

        meta = await AsyncAgentSecrets().set_secret("STRIPE_SECRET_KEY", SECRET_VALUE)

        assert meta.key_name == "STRIPE_SECRET_KEY"
        assert SECRET_VALUE not in mock_run.call_args.args
        assert mock_run.call_args.kwargs["input"] == SECRET_VALUE + "\n"


class TestSetSecretFromCommand:
    """``set_secret_from_command`` delegates the mint to the CLI."""

    @patch("agentsecrets._cli.run")
    def test_command_and_extract(self, mock_run) -> None:
        mock_run.return_value = _result()

        AgentSecrets().set_secret_from_command(
            "MINTED_KEY", "provider mint-key", extract="data.key"
        )

        args = mock_run.call_args.args
        assert args[:5] == ("secrets", "set", "MINTED_KEY", "--from-command", "provider mint-key")
        assert args[args.index("--extract") + 1] == "data.key"
        assert mock_run.call_args.kwargs["input"] is None

    @patch("agentsecrets._cli.run")
    async def test_async_command(self, mock_run) -> None:
        mock_run.return_value = _result()

        meta = await AsyncAgentSecrets().set_secret_from_command("K", "mint")

        assert meta.key_name == "STRIPE_SECRET_KEY"
        assert "--from-command" in mock_run.call_args.args


class TestGenerateSecret:
    """``generate_secret`` mints in the CLI and never returns a value."""

    @patch("agentsecrets._cli.run")
    def test_generate_flags(self, mock_run) -> None:
        mock_run.return_value = _result()

        meta = AgentSecrets().generate_secret("NEW_TOKEN", length=48)

        assert isinstance(meta, StoredMeta)
        args = mock_run.call_args.args
        assert "--generate" in args
        assert args[args.index("--length") + 1] == "48"
        assert mock_run.call_args.kwargs["input"] is None

    @patch("agentsecrets._cli.run")
    async def test_async_generate(self, mock_run) -> None:
        mock_run.return_value = _result()

        meta = await AsyncAgentSecrets().generate_secret("NEW_TOKEN")

        assert meta.fingerprint == "abc123def456"
        assert "--generate" in mock_run.call_args.args
