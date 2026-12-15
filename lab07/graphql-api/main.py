"""
CNC302 Лаб 7 — GraphQL давхарга (өөрсдийн REGISTRY + InfluxDB 3 дээр)

Хоёр эх сурвалжийг нэг схемд нэгтгэнэ:
  1. `registry` (Лаб 2, FastAPI, :8090) — төхөөрөмж, firmware, OTA тараалт
  2. `influxdb` (:8181, SQL)            — цаг цувааны хэмжилт

ThingsBoard энд БАЙХГҮЙ. Шалтгаан нь зөвхөн санах ой биш (Pi 3B-д 1 GB):
худалдааны платформ нь provisioning ба API-г хар хайрцаг болгодог. Бид
Лаб 2-т бүртгэлээ өөрсдөө бичсэн тул одоо түүн дээр GraphQL давхарга
барихад юу ч нуугдахгүй. (ThingsBoard-ыг харьцуулах хүсвэл сонголтот
overlay: `docker compose -f docker-compose.yml -f docker-compose.tb.yml
--profile tb up -d`. Энэ кодод ХЭРЭГГҮЙ.)

Гурван давхарга:
  1. REST клиент      — registry, InfluxDB рүү хандана
  2. GraphQL схем     — нэг хүсэлтээр олон эх сурвалжаас өгөгдөл нэгтгэнэ
  3. Эрхийн шалгалт   — OIDC токен + RBAC үүрэг

  http://<laptop>:8000/graphql   — GraphiQL тоглоомын талбар
  http://<laptop>:8000/health    — эрүүл мэндийн шалгалт

⚠ Байршил: энэ үйлчилгээ ҮҮЛНИЙ давхаргад (зөөврийн компьютер) ажиллана.
  Pi 3B нь зөвхөн ирмэгийн үүрэгтэй.

"""
from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Optional

import httpx
import paho.mqtt.client as mqtt
import strawberry
from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from starlette.concurrency import run_in_threadpool
from strawberry.extensions import (
    DisableIntrospection,
    MaxAliasesLimiter,
    MaxTokensLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import GraphQLRouter

# Хостоос: http://localhost:8090 / compose сүлжээн дотроос: http://registry:8090
REGISTRY_URL = os.environ.get("REGISTRY_URL", "http://localhost:8090")
INFLUX_URL = os.environ.get("INFLUX_URL", "http://localhost:8181")
INFLUX_DB = os.environ.get("INFLUX_DB", "cnc302")
INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN", "")
REGISTRY_READ_TOKEN = os.environ.get("REGISTRY_READ_TOKEN", "")
OIDC_ISSUER = os.environ.get("OIDC_ISSUER", "http://dex:5556/dex").rstrip("/")
MQTT_HOST = os.environ.get("MQTT_HOST", "emqx")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))

# UNS-ийн байрлал — тушаалын сэдэв үүсгэхэд хэрэгтэй (Лаб 3)
SITE = os.environ.get("SITE", "shutis")
AREA = os.environ.get("AREA", "mhts")
LINE = os.environ.get("LINE", "lab")

# ─────────────────────────── RBAC ───────────────────────────
# Үүрэг → зөвшөөрөгдсөн үйлдлүүд. Лаб 7-д үүнийг өргөтгөнө.
ROLES: dict[str, set[str]] = {
    "viewer": {"device:read", "telemetry:read"},
    "operator": {"device:read", "telemetry:read", "device:command"},
    "admin": {"device:read", "telemetry:read", "device:command",
              "device:write", "device:delete"},
}


@dataclass
class Principal:
    """Хүсэлт гаргаж буй этгээд."""
    subject: str
    roles: list[str]
    tenant: str = "default"
    expires_at: int | None = None

    @property
    def permissions(self) -> set[str]:
        out: set[str] = set()
        for r in self.roles:
            out |= ROLES.get(r, set())
        return out

    def require(self, perm: str) -> None:
        if perm not in self.permissions:
            raise PermissionError(
                f"'{perm}' эрх байхгүй. Таны үүрэг: {self.roles}")


# Zero Trust: токенгүй хүсэлт НЭГ Ч үүрэггүй. `whoami` л ажиллана,
# өгөгдлийн талбар бүр татгалзана.
ANONYMOUS = Principal(subject="anonymous", roles=[])


_jwks_cache: dict[str, dict] = {}
_jwks_fetched_at = float("-inf")
_jwks_lock = asyncio.Lock()
_lab_roles = {"admin@cnc302.mn": "admin", "operator@cnc302.mn": "operator"}


async def _signing_key(kid: str) -> dict:
    global _jwks_cache, _jwks_fetched_at
    async with _jwks_lock:
        age = time.monotonic() - _jwks_fetched_at
        # Refresh on rotation, with a cooldown for repeated unknown key IDs.
        if age >= 300 or (kid not in _jwks_cache and age >= 5):
            _jwks_fetched_at = time.monotonic()
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.get(f"{OIDC_ISSUER}/.well-known/openid-configuration")
                    response.raise_for_status()
                    discovery = response.json()
                    if discovery["issuer"] != OIDC_ISSUER:
                        raise JWTError("OIDC issuer mismatch")
                    response = await client.get(discovery["jwks_uri"])
                    response.raise_for_status()
                    keys = {
                        key["kid"]: key for key in response.json()["keys"]
                        if key.get("kty") == "RSA" and key.get("kid")
                        and key.get("alg", "RS256") == "RS256"
                        and key.get("use", "sig") == "sig"
                    }
                    if not keys:
                        raise JWTError("No OIDC signing keys")
                    _jwks_cache = keys
            except (JWTError, httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError) as exc:
                _jwks_cache = {}
                raise JWTError("OIDC key lookup failed") from exc
        if kid not in _jwks_cache:
            raise JWTError("Unknown key ID")
        return _jwks_cache[kid]


async def decode_token(token: str) -> Principal:
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid:
        raise JWTError("Invalid signing header")
    key = await _signing_key(kid)
    claims = await run_in_threadpool(
        jwt.decode, token, key, algorithms=["RS256"], audience="cnc302",
        issuer=OIDC_ISSUER, options={
            "require_exp": True, "require_iss": True, "require_aud": True,
            "require_sub": True, "verify_at_hash": False,
        },
    )
    expires_at = int(claims["exp"])
    if time.time() >= expires_at:
        raise JWTError("Token expired")
    email = claims.get("email")
    role = "viewer"
    if claims.get("email_verified") is True and isinstance(email, str):
        role = _lab_roles.get(email, role)
    return Principal(subject=claims["sub"], roles=[role],
                     tenant=claims.get("tenant", "default"), expires_at=expires_at)


async def get_principal(authorization: Optional[str] = Header(None)) -> Principal:
    if not authorization:
        return ANONYMOUS
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer токен шаардлагатай")
    try:
        return await decode_token(authorization.split(" ", 1)[1])
    except (JWTError, TypeError, ValueError, OverflowError) as exc:
        raise HTTPException(401, "Токен хүчингүй") from exc


# ─────────────────────── Registry клиент (Лаб 2) ───────────────────────

class RegistryClient:
    """Лаб 2-ын бүртгэлийн REST клиент."""

    def __init__(self, base: str, token: str) -> None:
        self.base = base.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    async def get(self, path: str, **params):
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(f"{self.base}{path}", params=params, headers=self.headers)
            r.raise_for_status()
            return r.json()


registry = RegistryClient(REGISTRY_URL, REGISTRY_READ_TOKEN)


async def influx_sql(q: str, **params) -> list[dict]:
    payload = {"db": INFLUX_DB, "q": q, "format": "json"}
    if params:
        payload["params"] = params
    async with httpx.AsyncClient(timeout=30) as c:
        headers = {"Authorization": f"Bearer {INFLUX_TOKEN}"} if INFLUX_TOKEN else {}
        r = await c.post(f"{INFLUX_URL}/api/v3/query_sql", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()


# ─────────────────────────── GraphQL схем ───────────────────────────

@strawberry.type
class Reading:
    time: str
    device: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    vibration_rms: Optional[float] = None


@strawberry.type
class Firmware:
    id: str
    version: str
    size: int
    sha256: str


@strawberry.type
class DeviceStats:
    avg: float | None
    min: float | None
    max: float | None
    samples: int


@strawberry.type
class Device:
    id: str
    name: str
    type: str
    label: Optional[str] = None
    state: Optional[str] = None          # provisioned | active | revoked
    fw_version: Optional[str] = None
    last_seen: Optional[int] = None

    @strawberry.field
    async def readings(self, info: strawberry.Info, limit: int = 20) -> list[Reading]:
        """
        Энэ бол GraphQL-ийн гол давуу тал: клиент нэг хүсэлтээр
        төхөөрөмж + түүний хэмжилтийг зэрэг авна. REST дээр 1 + N хүсэлт.
        """
        p: Principal = info.context["principal"]
        p.require("telemetry:read")
        rows = await influx_sql(
            f"SELECT time, device, temperature, humidity, vibration_rms "
            f"FROM telemetry WHERE device = $device "
            f"ORDER BY time DESC LIMIT {max(0, min(int(limit), 500))}",
            device=self.name)
        return [Reading(time=str(r.get("time")), device=str(r.get("device")),
                        temperature=r.get("temperature"),
                        humidity=r.get("humidity"),
                        vibration_rms=r.get("vibration_rms")) for r in rows]


def to_device(d: dict) -> Device:
    """registry-ийн JSON мөрийг GraphQL төрөл рүү."""
    return Device(id=str(d.get("id", "")), name=str(d.get("id", "")),
                  type=str(d.get("label") or "device"),
                  label=d.get("label"), state=d.get("state"),
                  fw_version=d.get("fw_version"), last_seen=d.get("last_seen"))


@strawberry.type
class Query:
    @strawberry.field
    async def whoami(self, info: strawberry.Info) -> str:
        p: Principal = info.context["principal"]
        return (f"subject={p.subject} roles={','.join(p.roles)} "
                f"tenant={p.tenant} perms={','.join(sorted(p.permissions))}")

    @strawberry.field
    async def devices(self, info: strawberry.Info, limit: int = 50,
                      state: Optional[str] = None) -> list[Device]:
        p: Principal = info.context["principal"]
        p.require("device:read")
        params = {"limit": min(limit, 200)}
        if state:
            params["state"] = state
        data = await registry.get("/devices", **params)
        return [to_device(d) for d in data.get("devices", [])]

    @strawberry.field
    async def device(self, info: strawberry.Info, name: str) -> Optional[Device]:
        p: Principal = info.context["principal"]
        p.require("device:read")
        try:
            data = await registry.get("/devices", limit=500)
        except httpx.HTTPError:
            return None
        # Шүүлтийг ЭНД хийж байгаа нь санамсаргүй биш: бүртгэлийн ID-г
        # SQL/URL-д залгахгүй тул тарилгын гадаргуу багасна.
        for d in data.get("devices", []):
            if str(d.get("id")) == name:
                return to_device(d)
        return None

    @strawberry.field
    async def firmware(self, info: strawberry.Info) -> list[Firmware]:
        """Бүртгэлд байршуулсан firmware хувилбарууд (Лаб 2-ын OTA)."""
        p: Principal = info.context["principal"]
        p.require("device:read")
        data = await registry.get("/firmware")
        return [Firmware(id=str(f.get("id", "")), version=str(f.get("version", "")),
                         size=int(f.get("size", 0)), sha256=str(f.get("sha256", "")))
                for f in data.get("firmware", [])]

    @strawberry.field
    async def anomalies(self, info: strawberry.Info, hours: int = 24, limit: int = 100) -> list[Reading]:
        """Лаб 6-ийн ирмэгийн дүгнэлтээр илэрсэн гажлууд."""
        p: Principal = info.context["principal"]
        p.require("telemetry:read")
        rows = await influx_sql(
            f"SELECT time, device, temperature, vibration_rms FROM telemetry "
            f"WHERE vibration_rms > 1.5 "
            f"AND time > now() - INTERVAL '{int(hours)} hours' "
            f"ORDER BY time DESC LIMIT {min(limit, 500)}")
        return [Reading(time=str(r.get("time")), device=str(r.get("device")),
                        temperature=r.get("temperature"),
                        vibration_rms=r.get("vibration_rms")) for r in rows]

    @strawberry.field
    async def device_stats(self, info: strawberry.Info, device: str, hours: int) -> DeviceStats:
        info.context["principal"].require("telemetry:read")
        if not 1 <= hours <= 720:
            raise ValueError("hours must be between 1 and 720")
        rows = await influx_sql(
            "SELECT avg(temperature) AS avg, min(temperature) AS min, "
            "max(temperature) AS max, count(temperature) AS samples "
            f"FROM telemetry WHERE device = $device AND time > now() - INTERVAL '{hours} hours'",
            device=device,
        )
        row = rows[0] if rows else {}
        return DeviceStats(avg=row.get("avg"), min=row.get("min"),
                           max=row.get("max"), samples=row.get("samples", 0))


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def send_command(self, info: strawberry.Info, device: str, command: str) -> str:
        p: Principal = info.context["principal"]
        p.require("device:command")     # ← viewer энд татгалзана
        # TODO(оюутан): тушаалыг UNS-ийн cmd сэдэв рүү нийтлэх.
        #   Топик: cnc302/{SITE}/{AREA}/{LINE}/{device}/cmd
        #   paho-mqtt-ээр EMQX (үүл) рүү нийтэлбэл гүүр Pi рүү дамжуулна.
        topic = f"cnc302/{SITE}/{AREA}/{LINE}/{device}/cmd"
        return (f"'{command}' тушаалыг {topic} руу илгээхээр хүлээн авлаа "
                f"(хэрэгжүүлээгүй — оюутны даалгавар)")


extensions = [
    QueryDepthLimiter(max_depth=6),
    MaxAliasesLimiter(max_alias_count=15),
    MaxTokensLimiter(max_token_count=1000),
]
if os.environ.get("ENV") != "dev":
    extensions.append(DisableIntrospection())
schema = strawberry.Schema(query=Query, mutation=Mutation, extensions=extensions)


async def context_getter(principal: Principal = Depends(get_principal)) -> dict:
    return {"principal": principal}


@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    subscribers: set[asyncio.Queue[str]] = set()
    app.state.telemetry_subscribers = subscribers

    def fan_out(message: str) -> None:
        for queue in subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            client.subscribe("cnc302/+/+/+/+/telemetry")

    def on_message(client, userdata, message):
        try:
            payload = message.payload.decode("utf-8")
        except UnicodeDecodeError:
            return
        loop.call_soon_threadsafe(fan_out, payload)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(MQTT_HOST, MQTT_PORT)
    client.loop_start()
    try:
        yield
    finally:
        client.disconnect()
        await asyncio.to_thread(client.loop_stop)


app = FastAPI(title="CNC302 GraphQL API", version="lab07", lifespan=lifespan)
app.include_router(GraphQLRouter(schema, context_getter=context_getter),
                   prefix="/graphql")


@app.websocket("/ws/telemetry")
async def telemetry(websocket: WebSocket, authorization: Annotated[str | None, Header()] = None):
    # Browser WebSockets cannot set an Authorization header. The lab client may
    # supply its token in the query string, with the header taking precedence.
    if authorization is None and (query_token := websocket.query_params.get("token")):
        authorization = f"Bearer {query_token}"
    try:
        principal = await get_principal(authorization)
        principal.require("telemetry:read")
    except (HTTPException, PermissionError):
        await websocket.close(code=1008)
        return

    async def wait_for_disconnect():
        while (await websocket.receive())["type"] != "websocket.disconnect":
            pass

    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
    subscribers = websocket.app.state.telemetry_subscribers
    await websocket.accept()
    subscribers.add(queue)
    disconnected = asyncio.create_task(wait_for_disconnect())
    try:
        async with asyncio.timeout(principal.expires_at - time.time()):
            while True:
                message = asyncio.create_task(queue.get())
                try:
                    done, _ = await asyncio.wait(
                        (message, disconnected), return_when=asyncio.FIRST_COMPLETED)
                    if disconnected in done:
                        return
                    await websocket.send_text(message.result())
                finally:
                    if not message.done():
                        message.cancel()
                        await asyncio.gather(message, return_exceptions=True)
    except TimeoutError:
        await websocket.close(code=1008, reason="Token expired")
    except WebSocketDisconnect:
        pass
    finally:
        subscribers.discard(queue)
        disconnected.cancel()
        await asyncio.gather(disconnected, return_exceptions=True)


@app.get("/health")
async def health() -> dict:
    out = {"status": "ok", "checks": {}}
    async with httpx.AsyncClient(timeout=5) as c:
        for name, url in (("registry", f"{REGISTRY_URL}/health"),
                          ("influxdb", f"{INFLUX_URL}/health")):
            try:
                r = await c.get(url)
                out["checks"][name] = r.status_code
                if not r.is_success:
                    out["status"] = "degraded"
            except Exception as exc:  # noqa: BLE001
                out["checks"][name] = str(exc)
                out["status"] = "degraded"
    return out


@app.get("/rest/devices")
async def rest_devices(principal: Principal = Depends(get_principal),
                       limit: int = 50) -> dict:
    """
    REST-ийн адил төгсгөлийн цэг — GraphQL-тэй харьцуулах зорилготой.
    Анхаар: энэ нь ЗӨВХӨН төхөөрөмжийн жагсаалт буцаана. Хэмжилт авахын
    тулд клиент N нэмэлт хүсэлт хийх ёстой (1+N асуудал).
    """
    try:
        principal.require("device:read")
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    data = await registry.get("/devices", limit=min(limit, 200))
    return {"count": len(data.get("devices", [])),
            "devices": [{"id": d["id"], "name": d["id"],
                         "state": d.get("state")}
                        for d in data.get("devices", [])]}
