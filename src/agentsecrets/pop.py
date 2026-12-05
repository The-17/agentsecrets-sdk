"""Proof-of-possession transport for the Python SDK.

The workload token and proof seed are separate secrets. The seed is never
embedded in the token and is never logged. The signature wire format matches
the CLI and resolver shared vector: METHOD\nPATH\nTIMESTAMP.
"""

from __future__ import annotations

import base64
import os
import time
from collections.abc import Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .errors import AgentSecretsError

PROOF_HEADER = "X-AS-PoP"
TIMESTAMP_HEADER = "X-AS-PoP-TS"
SEED_ENV = "AGENTSECRETS_POP_SEED"
RESOLVE_PATH = "/v1/resolve"


def proof_headers(method: str, path: str, seed: str | None = None) -> dict[str, str]:
    """Return PoP headers for a resolver request.

    An absent seed is legitimate for older tokens with no cnf_key. A present
    but malformed seed fails closed instead of sending a request the resolver
    will reject with an opaque 401.
    """
    raw = seed if seed is not None else os.environ.get(SEED_ENV, "")
    raw = raw.strip()
    if not raw:
        return {}
    try:
        key_bytes = base64.b64decode(raw, validate=True)
    except Exception as exc:  # noqa: BLE001 - base64 errors are not typed usefully
        raise AgentSecretsError("AGENTSECRETS_POP_SEED is not valid base64") from exc
    if len(key_bytes) != 32:
        raise AgentSecretsError("AGENTSECRETS_POP_SEED must be a 32-byte Ed25519 seed")

    timestamp = str(int(time.time()))
    message = f"{method.upper()}\n{path}\n{timestamp}".encode()
    signature = Ed25519PrivateKey.from_private_bytes(key_bytes).sign(message)
    return {
        PROOF_HEADER: base64.b64encode(signature).decode("ascii"),
        TIMESTAMP_HEADER: timestamp,
    }


def merge_proof_headers(headers: Mapping[str, str], method: str, path: str) -> dict[str, str]:
    """Copy headers and add PoP when a seed is configured."""
    out = dict(headers)
    out.update(proof_headers(method, path))
    return out
