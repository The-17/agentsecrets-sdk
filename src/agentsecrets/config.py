from __future__ import annotations

import os
import warnings


class Settings:
    """Global configuration settings for AgentSecrets SDK.

    Can be set programmatically:
        from agentsecrets import settings
        settings.environment = "staging"  # Automatically switches environment in background
        settings.use_cloud = True          # Explicitly route calls to Cloud Resolver
    """
    def __init__(self) -> None:
        self.port = int(os.environ.get("AGENTSECRETS_PORT", 8765))
        self.workspace = os.environ.get("AGENTSECRETS_WORKSPACE")
        self.project = os.environ.get("AGENTSECRETS_PROJECT")
        self._environment = os.environ.get("AGENTSECRETS_ENV") or os.environ.get("AS_ENV")
        self._mode: str | None = self._mode_from_env()
        self._cloud_resolver_url: str | None = None

        has_token = bool(
            os.environ.get("AGENTSECRETS_TOKEN") or os.environ.get("AS_AGENT_TOKEN")
        )
        if self._mode == "cloud":
            warnings.warn(
                "AgentSecrets: cloud mode is explicitly enabled by the environment. "
                "Calls route through the cloud resolver and are billed to the "
                "workspace bound to the workload token.",
                stacklevel=2,
            )
        elif has_token:
            warnings.warn(
                "AgentSecrets: a workload token is present but no mode was chosen "
                "explicitly, so the SDK stays local. Set AGENTSECRETS_MODE=cloud or "
                "AGENTSECRETS_USE_CLOUD=1 to route through the cloud resolver.",
                stacklevel=2,
            )

    @staticmethod
    def _mode_from_env() -> str | None:
        """Read an explicit mode from the environment, or ``None``.

        Precedence matches the CLI: ``AGENTSECRETS_MODE`` wins over
        ``AGENTSECRETS_USE_CLOUD``. A workload token in the environment does
        *not* select cloud here. Token presence is the CLI router's lowest
        fallback, and only the CLI (which also reads project and global config)
        can apply it correctly. The SDK stays out of that decision unless the
        caller asked explicitly, so a stray token cannot move a local workflow
        onto a billed cloud path.
        """
        env_mode = (os.environ.get("AGENTSECRETS_MODE") or "").strip().lower()
        env_cloud = (os.environ.get("AGENTSECRETS_USE_CLOUD") or "").strip().lower()

        implied: str | None = None
        if env_cloud in ("true", "1"):
            implied = "cloud"
        elif env_cloud in ("false", "0"):
            implied = "local"
        elif env_cloud:
            raise ValueError(
                f"AGENTSECRETS_USE_CLOUD must be true, 1, false or 0, got {env_cloud!r}"
            )

        if env_mode:
            if env_mode not in ("local", "cloud"):
                raise ValueError(
                    f"AGENTSECRETS_MODE must be 'local' or 'cloud', got {env_mode!r}"
                )
            if implied is not None and implied != env_mode:
                raise ValueError(
                    f"AGENTSECRETS_MODE={env_mode!r} conflicts with "
                    f"AGENTSECRETS_USE_CLOUD; set only one"
                )
            return env_mode
        return implied

    @property
    def environment(self) -> str | None:
        return self._environment

    @environment.setter
    def environment(self, value: str) -> None:
        if not value:
            raise ValueError("Environment name cannot be empty")
        if value == self._environment:
            return

        # Trigger background CLI command to switch project environment context
        from ._cli import run as _cli_run
        try:
            _cli_run("environment", "switch", value)
            self._environment = value
        except Exception as e:
            raise ValueError(f"Failed to switch AgentSecrets environment to '{value}': {e}")

    @property
    def mode(self) -> str:
        """Resolution mode: 'local' (offline OS Keychain proxy) or 'cloud' (Cloud Resolver).

        This is the *effective* mode. When nothing was chosen explicitly it
        reports 'local', but :attr:`explicit_mode` stays ``None``, which tells
        ``call()`` to let the CLI router decide — including its token fallback.
        """
        if self._mode is not None:
            return self._mode
        return "local"

    @mode.setter
    def mode(self, value: str) -> None:
        if value not in ("local", "cloud"):
            raise ValueError("mode must be either 'local' or 'cloud'")
        self._mode = value

    @property
    def explicit_mode(self) -> str | None:
        """The mode the caller chose, or ``None`` to defer to the CLI router."""
        return self._mode

    @property
    def use_cloud(self) -> bool:
        return self.mode == "cloud"

    @use_cloud.setter
    def use_cloud(self, value: bool) -> None:
        self._mode = "cloud" if value else "local"

    @property
    def cloud_resolver_url(self) -> str:
        if self._cloud_resolver_url:
            return self._cloud_resolver_url
        # One resolver host. No environment variable or config file can move
        # credential resolution or billing off the official service.
        return "https://resolver.agentsecrets.tech"

    @cloud_resolver_url.setter
    def cloud_resolver_url(self, value: str) -> None:
        self._cloud_resolver_url = value

    @property
    def token(self) -> str | None:
        return os.environ.get("AGENTSECRETS_TOKEN") or os.environ.get("AS_AGENT_TOKEN")


settings = Settings()
