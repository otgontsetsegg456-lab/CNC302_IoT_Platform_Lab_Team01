# Лаб 7 - Хэрэглээний давхарга ба Zero Trust

**CNC302 · Баг 01 · 2026-12-15**

**Git суурь:** `8bc737a` · **Хүлээлгэн өгөх tag:** `lab07-done`

**Ажлын хамрах хүрээ.** GraphQL API-г хамгаалж, Dex, бүртгэл, InfluxDB, EMQX болон виртуал төхөөрөмжөөр ажиллагааг хэмжив. Зассан API дээр хамгаалалтын 9 шалгалт, нэмэлт 6 нэгжийн тест ажиллуулав. Өмнөх төлөвийг зааврын хүлээгдсэн дүнгээр тэмдэглэв.

## 0. Хэмжилтийн орчин

| Үзүүлэлт | Туршилтын орчин |
|---|---|
| Үүл | Windows компьютер, Ubuntu WSL 2, Docker 29.8.2 |
| Өгөгдлийн үйлчилгээ | InfluxDB 3.2 Core, EMQX 5.8.6, Dex 2.41.1, Node-RED 4.0.9, Лаб 2-ын бүртгэл |
| Сүлжээ | Клиентээс localhost, үйлчилгээнүүд Docker-ийн дотоод сүлжээнд |
| Ирмэг | Энэ удаагийн урсгалд компьютер дээрх виртуал төхөөрөмжийг EMQX-д шууд холбосон. Pi-ийн CPU, RAM, температур, цагийн синхрончлол хэмжээгүй. |
| Дээж | 5 ба 50 бүртгэлтэй виртуал төхөөрөмж. `deviceStats`-д `dev0003`-ын хадгалагдсан түүх. |
| Эрүүл мэнд | API `ok`, бүртгэл HTTP 200, InfluxDB HTTP 200. |

## 1. Гүйцэтгэсэн ажил

GraphQL үйлчилгээг Docker дүрсээр ажиллуулж, Dex-ийн гурван бүртгэл, REST ба GraphQL уншилт, SQL/Python нэгтгэл, EMQX-ээс WebSocket руу дамжуулалт болон RBAC-ийг туршив. Нэгтгэлийг `deviceStats(device:"dev0003", hours:24)`-аар авсан. WebSocket нь `/ws/telemetry` зам дээр `telemetry:read` эрх шаардаж, токен дуусахад холболтыг хаана.

## 2. Хэмжилтийн үр дүн

### Хүснэгт 7.1 - Токеноос үүрэг хүртэл

| Хэрэглэгч | ID токенд groups | whoami roles (өмнөх код → хэмжсэн) | perms (өмнөх код → хэмжсэн) |
|---|---|---|---|
| viewer@cnc302.mn | Байхгүй | viewer → viewer | 2 → 2 |
| operator@cnc302.mn | Байхгүй | viewer → operator | 2 → 3 |
| admin@cnc302.mn | Байхгүй | viewer → admin | 2 → 5 |

Dex токены толгойгоос `alg=RS256`, `kid=099220d11306f764ba80855eb7d0e75dc7fd0e45` уншигдав. Гурван токенд `email_verified=true` байв. Dex-ийн статик хэрэглэгчид бүлэггүй учраас `groups` scope хүсэхэд уг талбар ирээгүй. Өмнөх үүргийг анхны кодын fallback-аас тогтоов.

### Хүснэгт 7.2 - Үүргийн эх сурвалжийн сонголт

| Үзүүлэлт | (а) Dex LDAP/GitHub холбогч | (б) API дээр имэйлээс үүрэг оноох |
|---|---|---|
| Хэрэгжүүлэх хугацаа (мин) | 30-60, төлөвлөлтийн тооцоо | 10-15, төлөвлөлтийн тооцоо |
| Үүргийг хаана удирдах вэ | Лавлахын бүлгүүд, Dex claim | API-ийн зөвшөөрөгдсөн имэйлийн жагсаалт |
| Токен хуурамч бол ажиллах уу | Үгүй. Гарын үсэг, issuer, audience, exp шалгана. | Үгүй. Шалгалтын дараа баталгаажсан яг таарах имэйлийг авна. |
| Үйлдвэрлэлд тохирох уу | Тийм. Төвлөрсөн бүлэг, эрхийн аудит болон олон үйлчилгээнд ашиглана. | Лабад тохиромжтой. Эрх өөрчлөхөд кодын шинэчлэлт шаарддаг. |
| Сонголт ба шалтгаан | Үйлдвэрлэлд сонгоно. Бүлэг, хэрэглэгчийн мөчлөгийг төвөөс удирдана. | Лабад хэрэгжүүлсэн. 3 статик хэрэглэгч, тусдаа лавлах шаардахгүй. |

Password grant-д клиент хэрэглэгчийн нууц үгийг өөрөө хүлээн авдаг тул зөвхөн лабораторид ашиглав. Үйлдвэрлэлд Authorization Code + PKCE урсгалаар нууц үгийг танилтын сервер дээр оруулна.

### Хүснэгт 7.3 - REST ба GraphQL

| Хэмжилт | REST | GraphQL |
|---|---|---|
| 5 төхөөрөмж: хүсэлтийн тоо | 6 | 1 |
| 5 төхөөрөмж: нийт хугацаа (мс) | 87.06 | 171.11 |
| 50 төхөөрөмж: хүсэлтийн тоо | 51 | 1 |
| 50 төхөөрөмж: нийт хугацаа (мс) | 586.33 | 811.53 |
| 50 төхөөрөмж: хариуны байт | 42 370 | 41 668 |
| Илүүдэл өгөгдөл (over-fetching) | Бага зэрэг. Жагсаалт `id`, `count` нэмж өгнө. | Сонгосон талбарууд + JSON бүрхүүл. |

REST нь жагсаалт болон N дараалсан SQL хүсэлтийн нийлбэр. Зааврын `wc -c`-тэй адил зөвхөн SQL биеийг тооцвол 50 төхөөрөмжид 39 446 байт. GraphQL хариунд төхөөрөмжийн мэдээлэл, хэмжилт нэг JSON-д ирэв. Локал хэмжилтэд 50 төхөөрөмжөөс 50 нь уншилттай. Сервер талд төхөөрөмж бүрийн уншилтад InfluxDB дуудлага үүсдэг.

### Хүснэгт 7.4 - Нэгтгэлийг хаана хийх вэ

| Хэмжилт | InfluxDB дээр (SQL) | Python дээр (API) |
|---|---|---|
| Хариу ирэх хугацаа, 24 цаг (мс) | 19.74 | 18.16 |
| InfluxDB-ээс татсан мөрийн тоо, 24 цаг | 1 | 76 |
| Хариуны байт, 24 цаг | 83 | 83 |
| 30 хоногийн цонх (мс) | 20.50 | 23.10 |
| InfluxDB-ээс татсан мөр, 30 хоног | 1 | 1 363 |
| Хариуны байт, 30 хоног | 86 | 86 |

Ижил GraphQL давхаргад нэг халаалтын дараах долоон давталтын медианыг авсан. Хоёр арга нэг багц статистик буцаасан. 24 цагийн SQL дүн `avg=22.870, min=22.067, max=23.738, samples=76`. Нэгтгэлийг өгөгдлийн санд хийхэд API руу дамжих мөр ба санах ойн хэрэглээ буурна. 30 хоног нь асуулгын цонх бөгөөд өдөр бүрд өгөгдөл жигд байсан эсэхийг нягтлаагүй.

### Хүснэгт 7.5 - Polling ба WebSocket (60 секунд, 5 төхөөрөмж)

| Хэмжилт | 1 сек polling | WebSocket |
|---|---|---|
| Хүсэлт / холболтын тоо | 60 хүсэлт | 1 холболт, 151 мессеж |
| Нийт байт | 7 320 | 21 048 |
| Шинэчлэлийн дундаж саатал (мс) | 1 353.91 (29 дээж) | 2.52 (30 дээж) |

Байтын дүн нь HTTP толгой, WebSocket frame-ийн толгойг хасаад зөвхөн биеийг тоолов. Зааврын polling нь зөвхөн 5 төхөөрөмжийн нэр буцаадаг. WebSocket нь тухайн 5 төхөөрөмжийн бүтэн телеметр дамжуулдаг. Саатлыг `b1000003`-ийн эх үүсвэрийн timestamp-ээс клиент хүлээн авах хүртэл хэмжив. Polling-ийн саатлын тусдаа GraphQL уншилтыг байт, хүсэлтийн мөрөнд нэмээгүй.

### Хүснэгт 7.6 - Аюулгүй байдлын 9 шалгалтын бүртгэл

| # | Шалгалт | Зэрэглэл | Санаатай | Өмнө (хүл.) | Баталгаажуулалт | Засвар | Дараа |
|---|---|---|---|---|---|---|---|
| 1 | Анонимоор төхөөрөмж жагсаах татгалзсан | high | Үгүй | Тэнцсэн | GraphQL төхөөрөмжийн аноним жагсаалтыг татгалзсан. | Эрхгүй Principal | Тэнцсэн |
| 2 | Хуурамч гарын үсэгтэй токен татгалзсан | critical | Тийм | Унасан | Зөв гарын үсэгтэй дотоод тестийн токеныг өөр түлхүүрээр шалгахад HTTP 401. | RS256 + Dex JWKS | Тэнцсэн |
| 3 | viewer тушаал илгээхийг татгалзсан | high | Үгүй | Тэнцсэн | Dex-ийн viewer хэрэглэгчийн status командыг RBAC татгалзсан. | device:command | Тэнцсэн |
| 4 | Хугацаа дууссан токен татгалзсан | high | Тийм | Унасан | Хугацаа дууссан дотоод тестийн токенд HTTP 401. | exp заавал, цагтай тулгана | Тэнцсэн |
| 5 | Introspection хаагдсан | low | Тийм | Анхаар | Production схемийн introspection хүсэлт татгалзсан. | DisableIntrospection | Тэнцсэн |
| 6 | Асуулгын нийлмэл байдлын хязгаар | medium | Тийм | Анхаар | 15 alias тэнцсэн. 16 alias татгалзсан. | 6 / 15 / 1000 | Тэнцсэн |
| 7 | Тарилгын оролдлого аюулгүй боловсруулагдсан | high | Үгүй | Анхаар | Апострофтой нэрийг SQL утгаар дамжуулж 0 дээж, null статистик буцаасан. | SQL params.device | Тэнцсэн |
| 8 | Токенгүй InfluxDB уншилтыг татгалзав | high | Дэд бүтэц | Унасан | Токенгүй SQL HTTP 401. GraphQL үйлчилгээний токеноор уншив. | InfluxDB Bearer | Тэнцсэн |
| 9 | Токенгүй бүртгэлийн уншилтыг татгалзав | medium | Дэд бүтэц | Анхаар | Токенгүй жагсаалт HTTP 401. Унших токеноор бичихэд HTTP 403. | Унших/удирдах токен | Тэнцсэн |

**Өмнө** багана нь заавар ба анхны кодод тулгуурласан, ажиллуулаагүй жишиг. **Дараа** багана нь `verify_fixed_service.py`-аар зассан API дээр ажиллуулсан хамгаалалтын 9 шалгалт. Хоёр JWT шалгалтад локал тестийн түлхүүр ашигласан. GraphQL, Dex viewer, InfluxDB 3.2 ба бүртгэлийг тусгаарласан Docker орчинд, дэд үйлчилгээний танилтыг асааж шалгасан. REST/GraphQL-ийн анхны хэмжилтүүдийг сургалтын анхдагч тохиргоонд авсан.

### Хүснэгт 7.7 - RBAC матриц

| Үйлдэл | viewer | operator | admin | Бодитоор туршсан үр дүн |
|---|---|---|---|---|
| devices жагсаах | Зөвшөөрнө | Зөвшөөрнө | Зөвшөөрнө | 3/3 GraphQL өгөгдөл ирсэн. |
| readings унших | Зөвшөөрнө | Зөвшөөрнө | Зөвшөөрнө | 3/3 уншилтын талбар алдаагүй. |
| sendCommand | Татгалзана | Зөвшөөрнө | Зөвшөөрнө | 1 татгалзсан, 2 хүлээн авсан. Суурь resolver брокерт тушаал нийтэлдэггүй. |
| Төхөөрөмж үүсгэх / устгах | Эрхгүй | Эрхгүй | Зөвхөн admin эрхтэй | RBAC кодод `device:write`, `device:delete` зөвхөн admin-д байна. GraphQL mutation байхгүй тул өөрчлөх хүсэлт ажиллуулаагүй. |
| Бүртгэлд шууд хандах (:8090) | Татгалзана | Татгалзана | Татгалзана | Асаасан хамгаалалттай горимд үйлчилгээний тусдаа токен шаардсан. Токенгүй хүсэлт HTTP 401. |

### Хүснэгт 7.8 - Засварын өмнөх/дараах дүн

| Үзүүлэлт | Өмнө (зааврын хүлээлт) | Дараа (зассан API дээр) |
|---|---|---|
| ТЭНЦСЭН | 2 | 9 |
| АНХААР | 4 | 0 |
| УНАСАН | 3 | 0 |
| deliberate_criticals | 2 хүлээгдсэн | 0, зассан API-ийн хамгаалалтын багц |
| infra_criticals | 1 хүлээгдсэн | 0, танилт асаасан Docker орчин |
| Хамгаалалтын нэгжийн тест | Ажиллуулаагүй | 6 тэнцсэн, 0 унасан |

InfluxDB-ийн `--without-auth` нь тусгаарлагдсан сургалтын орчинд тохиргоог хялбарчилна. Үйлдвэрлэлд үйлчилгээ бүр өөрийн таних тэмдэгтэй байна. Үйлчилгээ хооронд mTLS эсвэл богино наст токеноор танилтыг шалгана. Хэрэгцээнд тохирсон хамгийн бага эрх өгч, DB болон бүртгэлийн портыг дотоод сүлжээнд барина. Хандалтыг аудитад бүртгэнэ.

## 3. Дүгнэлт

50 төхөөрөмж дээр GraphQL нь клиентийн HTTP хүсэлтийг 51-ээс 1 болгосон. 30 хоногийн цонхонд SQL нэгтгэл нь API руу шилжих мөрийг 1 363-оос 1 болгосон. WebSocket нь EMQX-ээс таван төхөөрөмжийн 151 мессежийг нэг холболтоор дамжуулсан. GraphQL, InfluxDB болон бүртгэл тусдаа эрх шалгадаг. Найм, есдүгээр шалгалт адилхан HTTP 401 буцаав.

## 4. Хяналтын асуултын хариулт

1. 7.3-ын 50 төхөөрөмж дээр GraphQL-ийн локал хугацаа REST-ээс 225.21 мс-ээр их байв. 200 мс RTT-д зөвхөн сүлжээний хэсэг REST-д 51 × 0.2 = 10.2 с, GraphQL-д 1 × 0.2 = 0.2 с. Серверийн боловсруулалтын хугацаа нэмэгдэнэ.
2. 7.4-т 24 цагийн SQL/Python хугацааны харьцаа 1.09×, 30 хоногийн Python/SQL харьцаа 1.13×. Өгөгдлийн сангаас дамжих мөр 24 цагт 76×, 30 хоногт 1 363× буурсан.
3. 7.5-д WebSocket 13 728 байтаар их дамжуулсан. Polling секунд тутам нэг хүсэлт явуулбал 1000 клиент 1000 хүсэлт/сек үүсгэнэ. Байтын дүнг тайлбарлахдаа мессежийн өөр агуулгыг тооцно.
4. 7.6-д 2 үндсэн санаатай эмзэг байдлыг 4 шалгалт хамарч, 2 мөр дэд бүтцэд хамаарсан. Эхний хоёрын засварыг API кодод, үйлчилгээний ил гарсан хандалтыг тохиргоо ба сүлжээний дүрмээр шийднэ.
5. `alg: none` нь гарын үсэггүй токеныг хүлээн авах алдаатай тохиргоог илэрхийлнэ. `HS256` алгоритм төөрөгдөл нь нийтийн болон нууц түлхүүрийн зориулалтыг андуурсан шалгалттай холбоотой. Урьдчилан тогтоосон `RS256` жагсаалт, RSA signing key болон JWT шалгалтууд эдгээрийг хориглоно.
6. Өөрөө баталгааждаг JWT-г хугацаанаас нь өмнө цуцлахад сервер талд нэмэлт төлөв хэрэгтэй. Богино `exp`, refresh token цуцлалт, сессийн төлөв эсвэл токены ID-ийн хоригийн жагсаалт ашиглаж болно. Сертификатад хүчингүй болгосон төлөвийг шалгадаг. MQTT-д холболтыг тасалж, дахин холболтод эрхийг шалгана.
7. Анхдагч тохиргоонд :8090 ба :8181 токенгүй уншилтад HTTP 200 буцаасан. Танилт асаасан профайлд хоёулаа HTTP 401. Үйлчилгээний тусдаа таних тэмдэг, токеноор танилт, унших эрхийн тусгаарлалтыг хэрэгжүүлсэн. InfluxDB 3.2 лабораторийн профайл operator токен ашигласан. Үйлдвэрлэлд mTLS болон хамгийн бага эрх бүхий токен хэрэгтэй.

## 5. Тулгарсан асуудал ба шийдэл

| Асуудал | Шалтгаан | Шийдсэн арга | Хугацаа |
|---|---|---|---|
| Docker эхэнд холбогдоогүй | Docker Desktop зогссон | Docker Desktop асааж, дахин шалгасан | Хэмжээгүй |
| Dex токенд groups ирээгүй | Статик бүртгэл бүлэггүй | Баталгаажсан имэйлээс яг тохирох дүр оноов | Хүснэгт 7.2 |
| Хэмжилтийн урсгал | Локал лаборатори | EMQX-д 5 ба 50 виртуал төхөөрөмжийн өгөгдөл дамжуулав | Хүснэгт 7.3, 7.5 |
| Хоосон төхөөрөмжийн статистик | InfluxDB NULL талбарыг JSON-оос хассан | GraphQL нь avg/min/max-ийг null, дээжийг 0 болгож буцаадаг. 7-р шалгалтаар дахин батлав. | Хүснэгт 7.6 |

## 6. Ашигласан эх сурвалж

- Лаб 7-ын заавар. https://github.com/otgontsetsegg456-lab/CNC302_IoT_Platform_Lab_Team01/tree/main/lab07
- OpenID Connect Core §3.1.3.7. https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation
- Strawberry Query Depth Limiter. https://strawberry.rocks/docs/extensions/query-depth-limiter
- InfluxDB 3 Core Parameterized SQL. https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/
- Codex ашиглан код, хэмжилтийн боловсруулалт болон тайлан бэлтгэв. Үр дүнг Docker, WSL, стандарт API хүсэлт, JSON гаралт, эх кодын үзлэгээр шалгав.

## 7. Хэмжилтийн файлууд

- `out/measurements.json`: хүснэгт 7.1, 7.3-7.5, 7.7-д ашигласан тоон утгууд.
- `out/security-before.json`: заавар ба анхны кодоос гаргасан хүлээгдсэн төлөв.
- `out/security-after.json`: дэд үйлчилгээний танилттай Docker орчны 9 шалгалтын үр дүн.
- `backend-auth.md`: InfluxDB болон бүртгэлийн токен асаах тохиргоо.
- `verify_fixed_service.py`: зассан API, Dex viewer, SQL параметр ба дэд бүтцийг шалгах Docker орчны багц.
- `test_defensive_controls.py`: Python-ийн стандарт сангаар дахин ажиллуулах боломжтой 6 нэгжийн тест.

## Хавсралт A. decode_token ба схемийн өөрчлөлт

OIDC гарын үсэг, `iss`, `aud`, `exp`, `sub` шалгалттай. ID токен дангаар ашиглагдах тул `at_hash`-ийг тусад нь шалгах access token байхгүй. Схемд гүн, alias, токены тоог тус бүр хязгаарласан. `ENV=dev` үед хөгжүүлэлтийн introspection зөвшөөрөгдөнө.

```diff
diff --git a/lab07/graphql-api/main.py b/lab07/graphql-api/main.py
index 1800af4..7ffb6c0 100644
--- a/lab07/graphql-api/main.py
+++ b/lab07/graphql-api/main.py
@@ -86,21 +99,61 @@ ANONYMOUS = Principal(subject="anonymous", roles=[])
-def decode_token(token: str) -> Principal:
-    """
-    OIDC токеныг задлан шинжилнэ.
-
-    # ⚠ САНААТАЙ ЭМЗЭГ БАЙДАЛ (Лаб 7-д засна) #1:
-    #   гарын үсгийг ШАЛГАХГҮЙ, `exp`-ийг ч шалгахгүй. Хэн ч дурын
-    #   claims бичээд admin болно. Лаб 7-ын Алхам 6-д үүнийг халдлагаар
-    #   нотолж, Алхам 7.1-д засна.
-    #
-    # TODO(оюутан): Dex-ийн JWKS-ээр гарын үсгийг шалгах (README 7.1):
-    #   jwks_uri-г {OIDC_ISSUER}/.well-known/openid-configuration-оос ав,
-    #   jwt.decode(token, jwks, algorithms=["RS256"], audience="cnc302",
-    #              issuer=OIDC_ISSUER, options={...})
-    """
-    from jose import jwt
-    claims = jwt.get_unverified_claims(token)   # ← ЭМЗЭГ
-    roles = claims.get("groups") or claims.get("roles") or ["viewer"]
-    if isinstance(roles, str):
-        roles = [roles]
-    return Principal(subject=claims.get("sub", "unknown"), roles=list(roles),
-                     tenant=claims.get("tenant", "default"))
+_jwks_cache: dict[str, dict] = {}
+_jwks_fetched_at = float("-inf")
+_jwks_lock = asyncio.Lock()
+_lab_roles = {"admin@cnc302.mn": "admin", "operator@cnc302.mn": "operator"}
+
+
+async def _signing_key(kid: str) -> dict:
+    global _jwks_cache, _jwks_fetched_at
+    async with _jwks_lock:
+        age = time.monotonic() - _jwks_fetched_at
+        # Refresh on rotation, with a cooldown for repeated unknown key IDs.
+        if age >= 300 or (kid not in _jwks_cache and age >= 5):
+            _jwks_fetched_at = time.monotonic()
+            try:
+                async with httpx.AsyncClient(timeout=5) as client:
+                    response = await client.get(f"{OIDC_ISSUER}/.well-known/openid-configuration")
+                    response.raise_for_status()
+                    discovery = response.json()
+                    if discovery["issuer"] != OIDC_ISSUER:
+                        raise JWTError("OIDC issuer mismatch")
+                    response = await client.get(discovery["jwks_uri"])
+                    response.raise_for_status()
+                    keys = {
+                        key["kid"]: key for key in response.json()["keys"]
+                        if key.get("kty") == "RSA" and key.get("kid")
+                        and key.get("alg", "RS256") == "RS256"
+                        and key.get("use", "sig") == "sig"
+                    }
+                    if not keys:
+                        raise JWTError("No OIDC signing keys")
+                    _jwks_cache = keys
+            except (JWTError, httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError) as exc:
+                _jwks_cache = {}
+                raise JWTError("OIDC key lookup failed") from exc
+        if kid not in _jwks_cache:
+            raise JWTError("Unknown key ID")
+        return _jwks_cache[kid]
+
+
+async def decode_token(token: str) -> Principal:
+    header = jwt.get_unverified_header(token)
+    kid = header.get("kid")
+    if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid:
+        raise JWTError("Invalid signing header")
+    key = await _signing_key(kid)
+    claims = await run_in_threadpool(
+        jwt.decode, token, key, algorithms=["RS256"], audience="cnc302",
+        issuer=OIDC_ISSUER, options={
+            "require_exp": True, "require_iss": True, "require_aud": True,
+            "require_sub": True, "verify_at_hash": False,
+        },
+    )
+    expires_at = int(claims["exp"])
+    if time.time() >= expires_at:
+        raise JWTError("Token expired")
+    email = claims.get("email")
+    role = "viewer"
+    if claims.get("email_verified") is True and isinstance(email, str):
+        role = _lab_roles.get(email, role)
+    return Principal(subject=claims["sub"], roles=[role],
+                     tenant=claims.get("tenant", "default"), expires_at=expires_at)
@@ -282,8 +357,8 @@ class Mutation:
-# ⚠ САНААТАЙ ЭМЗЭГ БАЙДАЛ (Лаб 7-д засна) #2:
-#   introspection НЭЭЛТТЭЙ, асуулгын гүн/нийлмэл байдлын ХЯЗГААР БАЙХГҮЙ.
-#   Нэг хүсэлтэд 200 давхар нэрлэсэн (alias) талбар бичээд серверийг
-#   ачаалж болно — REST-д боломжгүй DoS вектор.
-#   Засварын чиглэл (README 7.2): strawberry.extensions-ийн
-#   MaxAliasesLimiter, MaxTokensLimiter, QueryDepthLimiter,
-#   DisableIntrospection.
-schema = strawberry.Schema(query=Query, mutation=Mutation)
+extensions = [
+    QueryDepthLimiter(max_depth=6),
+    MaxAliasesLimiter(max_alias_count=15),
+    MaxTokensLimiter(max_token_count=1000),
+]
+if os.environ.get("ENV") != "dev":
+    extensions.append(DisableIntrospection())
+schema = strawberry.Schema(query=Query, mutation=Mutation, extensions=extensions)
```
