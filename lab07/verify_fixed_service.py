"""Defensive checks for the patched API and its local lab dependencies.

Provide CNC302_LAB_CLIENT_SECRET and CNC302_LAB_VIEWER_PASSWORD to the container.
Run from the repository root:
    docker exec -i -e CNC302_LAB_CLIENT_SECRET -e CNC302_LAB_VIEWER_PASSWORD cnc302-graphql python - < lab07/verify_fixed_service.py
"""
import asyncio
from collections import Counter
import json
import logging
import os
import time
from unittest.mock import AsyncMock, patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
from jose import jwt

import main


def key_pair():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()), public


async def run():
    pass_, warn, fail = "ТЭНЦСЭН", "АНХААР", "УНАСАН"
    checks = []

    def record(number, passed, details, severity, deliberate=False, issue=fail):
        checks.append({"id": number, "status": pass_ if passed else issue,
                       "detail": details, "severity": severity, "deliberate": deliberate})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app),
                                 base_url="http://fixed-api") as app, httpx.AsyncClient() as network:
        async def graphql(query, token=None, variables=None):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            return await app.post("/graphql", json={"query": query, "variables": variables}, headers=headers)

        def rejected(response, reason):
            return any(reason in error["message"] for error in response.json().get("errors", []))

        # Validate the normal auth and authorization entry points with the lab's viewer.
        anonymous = await graphql("{ devices(limit: 1) { name } }")
        record(1, rejected(anonymous, "device:read"), "GraphQL denied anonymous device listing.", "high")

        token_response = await network.post(f"{main.OIDC_ISSUER}/token",
            auth=("cnc302", os.environ["CNC302_LAB_CLIENT_SECRET"]),
            data={"grant_type": "password", "username": "viewer@cnc302.mn",
                  "password": os.environ["CNC302_LAB_VIEWER_PASSWORD"],
                  "scope": "openid email profile groups"})
        token_response.raise_for_status()
        token = token_response.json()["id_token"]
        control = await graphql("{ whoami }", token)
        assert "roles=viewer" in control.json().get("data", {}).get("whoami", "")
        command = await graphql('mutation { sendCommand(device: "dev0003", command: "status") }', token)
        record(3, rejected(command, "device:command"), "Dex viewer denied device:command.", "high")

        # Use a local signing fixture and replace only the key resolver. The real JWT
        # library and the normal HTTP auth path still verify the fixture.
        private, public = key_pair()
        _, different_public = key_pair()
        now = int(time.time())

        def issue(expires_at):
            return jwt.encode({"sub": "unit-fixture", "aud": "cnc302",
                               "iss": main.OIDC_ISSUER, "exp": expires_at},
                              private, algorithm="RS256", headers={"kid": "local-fixture"})

        valid = issue(now + 60)
        with patch.object(main, "_signing_key", AsyncMock(return_value=public)):
            valid_response = await graphql("{ whoami }", valid)
            expired = await graphql("{ whoami }", issue(now - 60))
        with patch.object(main, "_signing_key", AsyncMock(return_value=different_public)):
            wrong_key = await graphql("{ whoami }", valid)
        assert valid_response.status_code == 200 and "unit-fixture" in valid_response.json()["data"]["whoami"]
        record(2, wrong_key.status_code == 401, "Signed local fixture is rejected when the verification key differs (HTTP 401).",
               "critical", deliberate=True)
        record(4, expired.status_code == 401, "Expired signed local fixture is rejected (HTTP 401).",
               "high", deliberate=True)

        introspection = await graphql("{ __schema { queryType { name } } }", token)
        record(5, rejected(introspection, "introspection has been disabled"), "Schema metadata is disabled in the patched production schema.",
               "low", deliberate=True)

        def view_aliases(count):
            return "{ " + " ".join(f"field{i}: __typename" for i in range(count)) + " }"

        at_limit = (await graphql(view_aliases(15), token)).json()
        above_limit = await graphql(view_aliases(16), token)
        record(6, len(at_limit.get("data") or {}) == 15 and rejected(above_limit, "Allowed: 15"),
               "A metadata query with 15 aliases succeeds; 16 is rejected by the patched schema.",
               "medium", deliberate=True)

        stats = await graphql("query($name: String!) { deviceStats(device: $name, hours: 24) { avg min max samples } }",
                              token, {"name": "O'Neill meter"})
        record(7, stats.json().get("data") == {"deviceStats": {
                   "avg": None, "min": None, "max": None, "samples": 0}},
               "A regular device name containing an apostrophe is processed as data and returns no samples.",
               "high")

        influx = await network.post(f"{main.INFLUX_URL}/api/v3/query_sql",
            json={"db": main.INFLUX_DB, "q": "SELECT count(*) FROM telemetry", "format": "json"})
        registry = await network.get(f"{main.REGISTRY_URL}/devices", params={"limit": 1})
        record(8, influx.status_code in {401, 403}, f"Lab InfluxDB normal read returned HTTP {influx.status_code}.", "high")
        record(9, registry.status_code in {401, 403}, f"Lab registry normal read returned HTTP {registry.status_code}.",
               "medium", issue=warn)
        if main.INFLUX_TOKEN and main.REGISTRY_READ_TOKEN:
            listing = (await graphql("{ devices(limit:1) { name } }", token)).json()
            assert "devices" in listing.get("data", {}), "GraphQL could not read the protected registry"
            assert stats.json().get("data"), "GraphQL could not query protected InfluxDB"
            read_only = await network.post(f"{main.REGISTRY_URL}/devices", json={"count": 1},
                headers={"Authorization": f"Bearer {main.REGISTRY_READ_TOKEN}"})
            assert read_only.status_code == 403, "The registry read token must be denied write access"

    checks.sort(key=lambda item: item["id"])
    counts = Counter(item["status"] for item in checks)
    critical_failures = [item for item in checks if item["status"] == fail and item["severity"] in {"high", "critical"}]
    return {"summary": {status: counts[status] for status in (pass_, warn, fail)},
            "deliberate_criticals": sum(item["deliberate"] for item in critical_failures),
            "infra_criticals": int(checks[7]["status"] == fail),
            "results": checks}


if __name__ == "__main__":
    logging.getLogger("strawberry.execution").disabled = True
    print(json.dumps(asyncio.run(run()), ensure_ascii=True, indent=2))
