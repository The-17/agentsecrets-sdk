from __future__ import annotations

import os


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
        self._mode: str | None = None
        self._cloud_resolver_url: str | None = None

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
        """Resolution mode: 'local' (offline OS Keychain proxy) or 'cloud' (Cloud Resolver)."""
        if self._mode is not None:
            return self._mode

        env_use_cloud = os.environ.get("AGENTSECRETS_USE_CLOUD", "").lower() in ("true", "1")
        has_cloud_token = bool(os.environ.get("AGENTSECRETS_TOKEN") or os.environ.get("AS_AGENT_TOKEN"))

        if env_use_cloud or has_cloud_token:
            return "cloud"
        return "local"

    @mode.setter
    def mode(self, value: str) -> None:
        if value not in ("local", "cloud"):
            raise ValueError("mode must be either 'local' or 'cloud'")
        self._mode = value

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
        return os.environ.get(
            "AGENTSECRETS_CLOUD_RESOLVER_URL",
            os.environ.get("AGENTSECRETS_API_URL", "https://secrets-api-orpin.vercel.app/api"),
        )

    @cloud_resolver_url.setter
    def cloud_resolver_url(self, value: str) -> None:
        self._cloud_resolver_url = value

    @property
    def token(self) -> str | None:
        return os.environ.get("AGENTSECRETS_TOKEN") or os.environ.get("AS_AGENT_TOKEN")


settings = Settings()
