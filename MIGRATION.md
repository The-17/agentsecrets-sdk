# Migrating from SDK v3.x to v4.x

SDK 4.0.0 adds cloud mode. Local mode keeps the v3 behavior: the SDK delegates to the `agentsecrets` CLI binary, which resolves secret values from the OS keychain through the local proxy. Cloud mode calls the pinned cloud resolver directly with `{{KEY}}` handles, so the CLI binary and keychain are not needed.

## Choose a mode

The SDK stays local by default. A workload token in the environment does not select cloud. Set an explicit mode to route calls to the cloud resolver.

```bash
export AGENTSECRETS_MODE=cloud
export AGENTSECRETS_TOKEN=<workload-token>
export AGENTSECRETS_POP_SEED=<base64-32-byte-ed25519-seed>
```

`AGENTSECRETS_USE_CLOUD=1` or `true` works instead of `AGENTSECRETS_MODE=cloud`. The SDK also accepts `AS_AGENT_TOKEN` as a workload token alias. `AGENTSECRETS_MODE` wins over `AGENTSECRETS_USE_CLOUD`, and conflicting values raise `ValueError`.

You can set the mode in Python instead.

```python
from agentsecrets import settings

settings.mode = "cloud"
```

`agentsecrets.call.call()` also takes `mode="cloud"` for a single call. `AgentSecrets.call()` reads `settings.mode`; it has no `mode` parameter.

## Cloud mode behavior

- Requests go to `https://resolver.agentsecrets.tech/v1/resolve`. No environment variable or config file can move resolution to another host.
- Requests carry `Authorization: Bearer <workload-token>` and `{{KEY_NAME}}` handles for secret injection. Secret values never enter your Python process.
- `AGENTSECRETS_POP_SEED` is optional. When set, the SDK signs requests with the 32-byte Ed25519 seed and adds `X-AS-PoP` and `X-AS-PoP-TS` headers. A malformed seed raises `AgentSecretsError` instead of sending the request.
- Target URLs must use `https://`. `basic` and `query` injection are rejected with `AgentSecretsError`; use local mode for those.
- `settings.environment`, `settings.workspace`, and `settings.project` are sent as the call scope.

## Public API

`AgentSecrets` and `AsyncAgentSecrets` remain the public entry points, and context managers still close resources. `await client.call(...)` works on `AsyncAgentSecrets`; `AgentSecrets.async_call(...)` remains for compatibility.

The old private call modules do not exist in v4. Use the public `AgentSecrets` client, or `from agentsecrets.call import call` for the functional API.
