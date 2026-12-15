"""Verify Lab 7 control wiring using only the Python standard library.

The unit tests use doubles for JWT, HTTP and GraphQL library integration.
Run with: python -m unittest discover -s lab07 -p test_defensive_controls.py
"""
import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Optional
import unittest
from unittest.mock import AsyncMock, Mock


SOURCE = Path(__file__).with_name("graphql-api") / "main.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))


class JWTError(Exception):
    pass


class HTTPException(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        super().__init__(message)


def load_nodes(nodes, bindings):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), bindings)
    return bindings


def function(name, owner=TREE):
    node = next(node for node in owner.body
                if isinstance(node, ast.AsyncFunctionDef) and node.name == name)
    node = ast.parse(ast.unparse(node)).body[0]
    node.decorator_list = []
    return node


class TokenControls(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.jwt = SimpleNamespace(
            get_unverified_header=Mock(return_value={"alg": "RS256", "kid": "test"}),
            decode=Mock(return_value={"sub": "viewer", "exp": 200}),
        )
        self.signing_key = AsyncMock(return_value={"kid": "test"})

        async def threadpool(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        self.api = load_nodes([function("decode_token"), function("get_principal")], {
            "jwt": self.jwt, "JWTError": JWTError, "HTTPException": HTTPException,
            "Header": lambda default: default, "Optional": Optional,
            "Principal": SimpleNamespace, "ANONYMOUS": SimpleNamespace(roles=[]),
            "_lab_roles": {}, "run_in_threadpool": threadpool, "_signing_key": self.signing_key,
            "OIDC_ISSUER": "https://issuer.example", "time": SimpleNamespace(time=lambda: 100),
        })

    async def test_verified_route_passes_pinned_jwt_configuration(self):
        role = await self.api["get_principal"]("Bearer fixture")
        self.assertEqual(role.roles, ["viewer"])
        self.signing_key.assert_awaited_once_with("test")
        self.jwt.decode.assert_called_once_with(
            "fixture", {"kid": "test"}, algorithms=["RS256"], audience="cnc302",
            issuer="https://issuer.example", options={"require_exp": True, "require_iss": True,
                "require_aud": True, "require_sub": True, "verify_at_hash": False})

    async def test_verifier_rejection_becomes_401(self):
        self.jwt.decode.side_effect = JWTError("signature rejected by verifier")
        with self.assertRaises(HTTPException) as error:
            await self.api["get_principal"]("Bearer fixture")
        self.assertEqual(error.exception.status_code, 401)

    async def test_expired_or_exactly_expiring_claims_are_rejected(self):
        for expires_at in (99, 100):
            with self.subTest(expires_at=expires_at):
                self.jwt.decode.return_value = {"sub": "viewer", "exp": expires_at}
                with self.assertRaises(HTTPException) as error:
                    await self.api["get_principal"]("Bearer fixture")
                self.assertEqual(error.exception.status_code, 401)

    async def test_header_policy_rejects_unapproved_algorithm(self):
        self.jwt.get_unverified_header.return_value = {"alg": "test-algorithm", "kid": "test"}
        with self.assertRaises(HTTPException) as error:
            await self.api["get_principal"]("Bearer fixture")
        self.assertEqual(error.exception.status_code, 401)
        self.signing_key.assert_not_awaited()
        self.jwt.decode.assert_not_called()


class SchemaControls(unittest.TestCase):
    def test_production_and_dev_extension_wiring(self):
        nodes = [node for node in TREE.body if (
            isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in {"extensions", "schema"}
                for target in node.targets)) or (
            isinstance(node, ast.If) and "extensions.append(DisableIntrospection())" in ast.unparse(node))]
        limits = {"depth": {"max_depth": 6}, "aliases": {"max_alias_count": 15},
                  "tokens": {"max_token_count": 1000}}

        def extension(name):
            return lambda **kwargs: (name, kwargs)

        for environment in (None, "production", "dev"):
            with self.subTest(environment=environment):
                make_schema = Mock()
                load_nodes(nodes, {
                    "QueryDepthLimiter": extension("depth"), "MaxAliasesLimiter": extension("aliases"),
                    "MaxTokensLimiter": extension("tokens"), "DisableIntrospection": extension("introspection"),
                    "strawberry": SimpleNamespace(Schema=make_schema), "Query": object(), "Mutation": object(),
                    "os": SimpleNamespace(environ={} if environment is None else {"ENV": environment}),
                })
                expected = dict(limits)
                if environment != "dev":
                    expected["introspection"] = {}
                self.assertEqual(dict(make_schema.call_args.kwargs["extensions"]), expected)


class SQLControls(unittest.IsolatedAsyncioTestCase):
    async def test_readings_and_stats_transmit_names_as_bound_parameters(self):
        device = "O'Neill meter"
        reading = {"time": "now", "device": device, "temperature": 20.0}
        stats = {"avg": 20.0, "min": 20.0, "max": 20.0, "samples": 1}
        post = AsyncMock(side_effect=[
            SimpleNamespace(raise_for_status=Mock(), json=lambda: [row]) for row in (reading, stats)
        ])

        class Client:
            async def __aenter__(self):
                return SimpleNamespace(post=post)

            async def __aexit__(self, *exc):
                pass

        device_type, query_type = (next(node for node in TREE.body
            if isinstance(node, ast.ClassDef) and node.name == name) for name in ("Device", "Query"))
        future = ast.parse("from __future__ import annotations").body[0]
        api = load_nodes([future, function("influx_sql"), function("readings", device_type),
                          function("device_stats", query_type)], {
            "httpx": SimpleNamespace(AsyncClient=lambda **_kwargs: Client()),
            "INFLUX_URL": "https://influx.example", "INFLUX_DB": "cnc302", "INFLUX_TOKEN": "fixture",
            "Reading": SimpleNamespace, "DeviceStats": SimpleNamespace,
        })
        info = SimpleNamespace(context={"principal": SimpleNamespace(require=Mock())})
        await api["readings"](SimpleNamespace(name=device), info)
        await api["device_stats"](None, info, device, 24)
        self.assertEqual(post.await_count, 2)
        for call in post.await_args_list:
            request = call.kwargs["json"]
            self.assertEqual(call.kwargs["headers"], {"Authorization": "Bearer fixture"})
            self.assertEqual(request["params"], {"device": device})
            self.assertIn("WHERE device = $device", request["q"])
            self.assertNotIn(device, request["q"])


if __name__ == "__main__":
    unittest.main()
