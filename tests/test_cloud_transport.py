import base64
import json
import os
import unittest
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from agentsecrets.call import _build_resolver_payload, call
from agentsecrets.errors import AgentSecretsError
from agentsecrets.pop import PROOF_HEADER, RESOLVE_PATH, TIMESTAMP_HEADER, proof_headers


class CloudTransportTests(unittest.TestCase):
    def setUp(self):
        self.seed = bytes(range(32))
        self.seed_b64 = base64.b64encode(self.seed).decode()
        self.old = {
            "AGENTSECRETS_TOKEN": os.environ.get("AGENTSECRETS_TOKEN"),
            "AGENTSECRETS_POP_SEED": os.environ.get("AGENTSECRETS_POP_SEED"),
            "AGENTSECRETS_MODE": os.environ.get("AGENTSECRETS_MODE"),
        }
        os.environ["AGENTSECRETS_TOKEN"] = "agt_test_token"
        os.environ["AGENTSECRETS_POP_SEED"] = self.seed_b64
        os.environ.pop("AGENTSECRETS_MODE", None)

    def tearDown(self):
        for key, value in self.old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_proof_headers_verify_with_shared_wire_format(self):
        headers = proof_headers("POST", RESOLVE_PATH, self.seed_b64)
        self.assertIn(PROOF_HEADER, headers)
        self.assertIn(TIMESTAMP_HEADER, headers)
        message = ("POST\n" + RESOLVE_PATH + "\n" + headers[TIMESTAMP_HEADER]).encode()
        signature = base64.b64decode(headers[PROOF_HEADER])
        key = Ed25519PrivateKey.from_private_bytes(self.seed).public_key()
        key.verify(signature, message)

    def test_payload_uses_key_handles(self):
        payload = _build_resolver_payload(
            "https://api.example.com/v1/charge",
            method="POST",
            body={"amount": 1},
            headers={"X-Trace": "abc"},
            bearer="STRIPE_KEY",
            body_field={"auth.token": "AUTH_KEY"},
            basic=None,
            header=None,
            query=None,
            form_field=None,
            agent_id="prod-agent",
        )
        self.assertEqual(payload["headers"]["Authorization"], "Bearer {{STRIPE_KEY}}")
        self.assertEqual(payload["headers"]["X-Trace"], "abc")
        self.assertEqual(json.loads(payload["body"])["auth"]["token"], "{{AUTH_KEY}}")
        self.assertEqual(payload["agent_id"], "prod-agent")

    def test_cloud_call_is_binary_free(self):
        response = MagicMock()
        response.status_code = 200
        response.text = ""
        response.json.return_value = {
            "status_code": 200,
            "body": "ok",
            "headers": {"content-type": "text/plain"},
            "redacted": False,
        }

        with patch("agentsecrets.call.httpx.post", return_value=response) as http, patch(
            "agentsecrets.call.subprocess.run", side_effect=AssertionError("binary used")
        ):
            result = call("https://api.example.com/v1", mode="cloud", bearer="API_KEY")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.text, "ok")
        http.assert_called_once()
        args, kwargs = http.call_args
        self.assertTrue(args[0].endswith(RESOLVE_PATH))
        self.assertIn(PROOF_HEADER, kwargs["headers"])
        self.assertNotIn("agt_test_token", json.dumps(kwargs["json"]))

    def test_basic_and_query_fail_closed(self):
        with self.assertRaises(AgentSecretsError):
            _build_resolver_payload(
                "https://api.example.com", method="GET", body=None, headers=None,
                bearer=None, basic="BASIC_KEY", header=None, query=None,
                body_field=None, form_field=None, agent_id=None,
            )
        with self.assertRaises(AgentSecretsError):
            _build_resolver_payload(
                "https://api.example.com", method="GET", body=None, headers=None,
                bearer=None, basic=None, header=None, query={"key": "QUERY_KEY"},
                body_field=None, form_field=None, agent_id=None,
            )


if __name__ == "__main__":
    unittest.main()
