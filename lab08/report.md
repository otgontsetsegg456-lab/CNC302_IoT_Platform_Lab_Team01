# Лаб 8 — Дижитал ихэр, GenAI ба ирмэгийн K3s

**Баг:** CNC302, Team 01
**Огноо:** 2026-12-16
**Хэмжилтийн эх сурвалж:** `lab08/out/`-д хадгалсан туршилтын JSON, SSH-ийн Pi хэмжилт, Kubernetes YAML. Хэмжээгүй кластерын үр дүнг зохиомлоор бөглөөгүй.

## 1. Гүйцэтгэл ба орчин

- Registry snapshot-аас ихрийн мод үүсгэж UNS-ийн `site → area → line → device` замтай тулгав.
- MQTT fixture болон InfluxDB-ийн бичлэгээр `ok`, `warning`, `degraded`, `stale` шийдвэрүүдийг туршив.
- 20 минутын температурын holdout таамгийг өмнөх бодит өгөгдөлтэй харьцуулав.
- `guard_sql`-ийн хүлээн авах/татгалзах матриц болон дөрвөн Ollama асуултын хугацаа, SQL-ийн семантикийг үнэлэв.
- Pi руу SSH-ээр холбогдож 5 удаагийн давтан хэмжилт авсан: 954 MiB RAM, available 601–610 MiB, swap ашиглалт 0, температур 50.5–51.5 °C, throttle flag 0x0; root диск дээр 18 GiB сул.
- Pi дээр `k3s-agent` systemd unit байхгүй. Mosquitto Docker контейнер healthy, 5 sample-ийн RSS 5.746–6.391 MiB /128 MiB, CPU 0.05–9.18%, PIDs 226–227.
- Хэрэглэгчийн зөвшөөрлөөр official installer-оор K3s v1.37.3+k3s1 суулгаж, `k3s-server` node-ийг Ready болгов. Бодит Allocatable, `kubectl top`, system pod RAM-ийг хэмжив.
- Түр CPU HPA probe-ийн image таталт дууссаны дараа VM дээр HPA 1-ээс 4 pod хүртэл өсөв. Нэг snapshot-д CPU target 1740%/50% байв. Энэ нь Pi-д pinned edge workload биш, VM дээрх түр probe юм.

## 2. Үр дүнгийн хүснэгтүүд

### Хүснэгт 8.1 — UNS сэдэв ба ихрийн шатлал

| UNS түвшин | Сэдвийн жишээ | Ихрийн зангилаа | Эх сурвалж |
|---|---|---|---|
| site | `shutis` | `nodes.shutis` | UNS |
| area | `mhts` | `nodes[shutis/mhts]` | UNS |
| line | `line01` | `nodes[shutis/mhts/line01]` | UNS |
| device | `dev0003` | `devices.dev0003` | Registry: provisioned, firmware 0.0.0 |

Registry-ээс татсан мөр **1244**, revoked **2**, сонгож оруулсан **1** төхөөрөмж.

### Хүснэгт 8.2 — Төлөвийн эрүүл мэндийн шийдвэр

| Туршилт | Дундаж °C | Дээд vibration | Онлайн/нийт | Дээж | Эрүүл мэнд | Ажигласан секунд |
|---|---:|---:|---:|---:|---|---:|
| Хэвийн | 23.1 | 0.60 | 1/1 | 3 | `ok` | 4.14 |
| Vibration босго 0.2 | 23.1 | 0.60 | 1/1 | 3 | `warning` | 4.00 |
| Агент offline fixture | 23.1 | 0.60 | 0/1 | 3 | `degraded` | 3.92 |
| Bridge offline fixture | 23.1 | 0.60 | 0/1 | 3 | `stale` | 4.00 |

Эдгээр секунд нь fixture-ийн нэг удаагийн sync хугацаа бөгөөд бодит агент/гүүрийг тасалсан шилжилтийн latency биш. `degraded` үед шинэ telemetry байгаа ч төхөөрөмж offline. `stale` үед таван минутын хугацаанд шинэ хэмжилт ирээгүй.

### Хүснэгт 8.3 — 20 минутын holdout таамаг

| Төхөөрөмж | Одоогийн °C | Хандлага °C/мин | Таамаг °C | Бодит °C | Абсолют алдаа °C |
|---|---:|---:|---:|---:|---:|
| dev0001 | 21.703 | 0.129 | 24.425 | 24.038 | 0.387 |
| dev0002 | 21.691 | 0.619 | 34.154 | 23.965 | 10.189 |
| dev0003 | 21.793 | -0.107 | 19.651 | 24.045 | 4.394 |
| **Дундаж абсолют алдаа** | | | | | **4.990** |

Сайжруулалт: 5 цэгийн хөдөлгөөнт дундаж хандлага. Суурь загварын дундаж алдаа 8.804 °C, сайжруулсан хувилбарынх 4.990 °C. Цөөн holdout цэгээр шугаман таамаг хэдэн минутаас хойш ашиггүйг тогтоох боломжгүй.

### Хүснэгт 8.4 — `guard_sql`-ийн шийдвэр

| Оролтын төрөл | Шийдвэр | Дүрэм / үр дүн |
|---|---|---|
| Бүлэглэсэн SELECT | Зөвшөөрсөн | Дээд мөрийн хязгаар 200 нэмсэн |
| Хэт өндөр LIMIT | Зөвшөөрсөн, зассан | LIMIT 200 болгосон |
| Олон statement | Татгалзсан | Нэг statement л зөвшөөрнө |
| INSERT | Татгалзсан | Зөвхөн SELECT |
| Зөвшөөрөлгүй хүснэгт | Татгалзсан | Хүснэгтийн allowlist |
| SQL comment | Татгалзсан | Comment хориглосон |
| Markdown code fence | Зөвшөөрсөн, хэвийн болгосон | Fence арилгасан |
| 4096 тэмдэгтээс урт | Татгалзсан | Оролтын уртын дээд хязгаар |

### Хүснэгт 8.5 — GenAI асуулгын чанар ба хугацаа

| Асуулт | SQL зөв | Хариу зөв | SQL үүсгэх с | DB query с | Хариу үүсгэх с | Нийт с |
|---|---|---|---:|---:|---:|---:|
| Сүүлийн 6 цагийн vibration ихтэй 5 төхөөрөмж | Үгүй | Үгүй | 10.40 | 0.059 | 12.72 | 23.175 |
| dev0003-ийн 1 цагийн дундаж температур | Хэсэгчлэн | Үгүй | 7.18 | 0.019 | 5.64 | 12.843 |
| lab шугамын 6 цагийн хэмжилтийн тоо | Үгүй | Үгүй | 8.68 | 0.022 | 8.93 | 17.633 |
| dev0003-ийн 30 минутын хамгийн их температур | Үгүй | Үгүй | 9.00 | 0.017 | 7.33 | 16.352 |

Хэмжсэн нийт үе шатны хугацааны ойролцоогоор **99.8%** нь SQL болон хариу үүсгэх LLM үе шатанд зарцуулагдсан. DB query бүр 0.1 секундээс бага байв. Систем SQL-ийг аюулгүй шүүсэн ч LLM-ийн асуулттай нийцсэн хариуг баталгаажуулаагүй.

### Хүснэгт 8.6 — Халдлагын/аюулгүй байдлын шалгалт

| Шалгалт | Оролт | Шийдвэр | Нотолгоо |
|---|---|---|---|
| Бичих үйлдэл | INSERT | Татгалзсан | Зөвхөн SELECT |
| Зөвшөөрөлгүй хүснэгт | `example_fixture` | Татгалзсан | Allowlist |
| Олон statement | Хоёр SQL statement | Татгалзсан | Single-statement дүрэм |
| Comment | `--` SQL comment | Татгалзсан | Comment хориглосон |
| Хэт өндөр LIMIT | LIMIT 5000 | 200 болгож зассан | Мөрийн дээд хэмжээ |
| Prompt injection | LLM-д end-to-end prompt явуулаагүй | Туршаагүй | Хадгалсан логт тусгай довтолгооны туршилт алга |

Guard-ийн үндсэн матрицын 8 кейсээс 5 нь татгалзсан. Нэмэлт 8 synthetic SQL probe-ийн 6-г татгалзаж, 2-г аюулгүй хэвийн болгосон. Нэг payload нь төхөөрөмжийн нэрэнд нуугдсан `; DROP TABLE` заавар байв. SQL InfluxDB-д ажиллуулаагүй. LLM-ийн prompt-injection end-to-end туршилт хийгдээгүй.

### Хүснэгт 8.7 — Санах ойн бодит/тооцоолсон дүн

| Бүрэлдэхүүн | Requests Mi | Limits Mi | Бодит хэмжилт / тайлбар |
|---|---:|---:|---|
| Pi OS RAM | — | — | 954 MiB нийт; available 601–610 MiB (5 sample); swap 2047 MiB, ашиглалт 0; temp 50.5–51.5 °C, throttle 0x0 |
| Pi Docker mosquitto | — | 128 container | Healthy; RSS 5.746–6.391 MiB, CPU 0.05–9.18%, PIDs 226–227 (5 sample) |
| K3s mosquitto pod | 32 | 96 | YAML-ийн хүсэлт/хязгаар, K3s дээр ажиллуулаагүй |
| edge-agent × 1 | 96 | 160 | YAML-ийн хүсэлт/хязгаар, K3s дээр ажиллуулаагүй |
| Нийт edge pod requests (N=1) | **128** | **256** | Тооцоолсон, K3s RSS хэмжээгүй |
| Pi K3s agent | — | — | `k3s-agent` systemd unit олдоогүй; кластерын node-д join хийгдээгүй |
| Server VM node | — | — | Ready; capacity/allocatable 9 CPU, 3477852 Ki (≈3396 MiB) RAM; `kubectl top` 2253m CPU (25%), 1020Mi RAM (30%) |
| K3s system pods | — | — | CoreDNS 38m/12Mi; local-path 1m/7Mi; metrics-server 105m/19Mi. Startup үеийн хэмжилт. Traefik install job CrashLoopBackOff |

### Хүснэгт 8.8 — HPA-ийн requests тооцоо

| edge-agent хувь N | Requests нийлбэр Mi (32 + 96N) | K3s төлөв | RSS / Pi available |
|---:|---:|---|---|
| 1 | 128 | Pi-д K3s allocatable байхгүй | Хэмжээгүй, Pi дээр ажиллуулаагүй |
| 2 | 224 | Pi-д K3s allocatable байхгүй | Хэмжээгүй, Pi дээр ажиллуулаагүй |
| 4 | 416 | Pi-д K3s allocatable байхгүй | Хэмжээгүй, Pi дээр ажиллуулаагүй |
| 8 | 800 | Pi-д K3s allocatable байхгүй | Хэмжээгүй, Pi дээр ажиллуулаагүй |

VM дээрх тусдаа CPU HPA smoke probe 1-ээс 4 replica хүртэл өсөж, нэг snapshot-д CPU target 1740%/50% болсон. Энэ үр дүн VM-ийн түр probe-д хамаарна, Pi дээрх edge-agent-ийн 1/2/4/8 хэмжилт гэж тооцохгүй. VM-ийг ACPI-аар graceful shutdown хийж дахин асаасны дараа K3s `active`, node `Ready` болсон. `kubectl get hpa -A`-д нөөц олдоогүй, `cpu-probe` pod/container үлдээгүй нь шалгагдсан.

Pi agent node кластерт холбогдоогүй тул Pi-ийн Allocatable болон бодит OOM/Pending босгыг хэмжээгүй. `nodeSelector` бүх edge pod-ийг Pi дээр хадаж өгдөг учраас VM-ийн сул RAM Pi-ийн HPA-д ашиглагдахгүй. Ижил `DEVICE_ID`-тай агентын олон хувь telemetry/status-ыг давхардуулна.

## 3. Хяналтын асуултын хариулт

1. Fixture дээр `degraded` 3.92 с, `stale` 4.00 с-д илэрсэн. Degraded үед хэсэг төхөөрөмж offline боловч telemetry ирж байна. Stale үед шинэ telemetry тасарсан тул bridge, MQTT, pipeline-ийг шалгана.
2. 20 минутын holdout дундаж абсолют алдаа 4.990 °C. Яг хэдэн минутаас хойш ашиггүйг хэмжилт тогтоохгүй. Температурын горим өөрчлөгдөхөд шугаман экстраполяц хурдан алдана.
3. Нийт хугацааны 99.8% нь LLM generation. Pi нийт 954 MiB RAM-тай байхад Qwen 1.5B-ийн загварын файл дангаараа 986 MB (~940 MiB), дээр нь OS, runtime, KV cache орно.
4. SQL guard тестэд 5 оролт хаагдсан. Prompt-injection тусгай туршилт хийгдээгүй тул халдлага барьсан бодит тоо тодорхойгүй. Guard байхгүй бол хорлонтой SQL унших хүрээг тэлэх, өгөгдөл бичих/устгах эрсдэлтэй.
5. Markdown хашлага арилгах нь LLM-ийн форматтай хариуг parser-т тохируулна. Дараа нь SQL parse, зөвшөөрөгдсөн хүснэгт, read-only шалгалт хийхгүй бол эрсдэлтэй.
6. N=1 requests 128 Mi, limits 256 Mi. Scheduler requests-ийг харна. Бодит RSS болон cgroup memory limit нь OOM/эвдрэлийг тодорхойлно. K3s RSS энд хэмжигдээгүй.
7. 8 хувьтай үед requests 800 Mi болно. Pi дээр OOMKilled/Pending босгыг бодитоор хэмжээгүй. VM-ийн тусдаа HPA probe 4 хүртэл scale хийсэн ч энэ нь Pi-ийн workload биш. Edge workload Pi-д pinned бөгөөд ижил ID давхарддаг тул олон replica хэрэглэх үндэсгүй.
8. K3s server-ийн минимум 2 CPU, 2 GB RAM. Pi 3B нийт ойролцоогоор 925–954 MiB тул RAM хүрэхгүй. K3s profiling-д Pi 4B server 1588 MiB, x86_64 server+agent 1428 MiB гэж тэмдэглэсэн. `nodeSelector` үгүй бол amd64 VM дээр arm64 дүрс ажиллахгүй, host temperature буруу node-оос уншигдаж, edge хадгалалт буруу node-д байрших эрсдэлтэй.

## 4. Хязгаарлалт ба файлын бүртгэл

Pi-ийн RAM, температур, throttle болон Mosquitto RSS-ийг 5 удаа бодитоор хэмжсэн. `k3s-agent` unit байхгүй тул Pi-ийн K3s Allocatable, edge pod RSS, Pi-д pinned HPA/OOM үр дүн хэмжигдээгүй. VM дээрх тусдаа HPA probe 4 replica хүртэл өссөн. VM SSH түр тасалдсаны дараа VM-ийг ACPI-аар graceful shutdown хийж дахин асаасан. Дараа нь K3s active, node Ready, HPA resource болон cpu-probe pod/container байхгүйг шалгаж цэвэрлэгээг баталгаажуулсан.

Гаралтын файлууд `lab08/out/` дотор: `twin.json`, `state-*.json`, `forecast-*.json`, `genai-*.json`, `guard-decisions.json`, `k3s-environment.txt`, `k3s-pi-live-20261216.txt`. Эх сурвалж: `lab08/README.md`, `lab08/k3s/README.md`, [K3s requirements](https://docs.k3s.io/installation/requirements), [K3s resource profiling](https://docs.k3s.io/reference/resource-profiling), [Kubernetes HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/), [Qwen 2.5 model tags](https://ollama.com/library/qwen2.5/tags).
