# Лаб 8 — Дижитал ихэр, GenAI ба ирмэгийн K3s

**Баг:** CNC302, Team 01
**Огноо:** 2026-12-16
**Хэмжилтийн эх сурвалж:** `lab08/out/`-д хадгалсан туршилтын JSON, SSH-ийн Pi хэмжилт, Kubernetes YAML болон Pi/K3s нэмэлт туршилтын хэрэглэгчийн илгээсэн хэмжилтийн зургууд. Зурагт харагдсан утгуудыг `team02`-ийн тусдаа хэмжилт гэж тэмдэглэв.

## 1. Гүйцэтгэл ба орчин

- Registry snapshot-аас ихрийн мод үүсгэж UNS-ийн `site → area → line → device` замтай тулгав.
- MQTT fixture болон InfluxDB-ийн бичлэгээр `ok`, `warning`, `degraded`, `stale` шийдвэрүүдийг туршив.
- 20 минутын температурын holdout таамгийг өмнөх бодит өгөгдөлтэй харьцуулав.
- `guard_sql`-ийн хүлээн авах/татгалзах матриц болон дөрвөн Ollama асуултын хугацаа, SQL-ийн семантикийг үнэлэв.
- Pi руу SSH-ээр холбогдож 5 удаагийн давтан хэмжилт авсан: 954 MiB RAM, available 601–610 MiB, swap ашиглалт 0, температур 50.5–51.5 °C, throttle flag 0x0; root диск дээр 18 GiB сул.
- Эхний SSH шалгалтаар холбогдсон Pi-д `k3s-agent` unit байгаагүй; Mosquitto Docker контейнер healthy, 5 sample-ийн RSS 5.746–6.391 MiB /128 MiB байв. Дараа нь хэрэглэгчийн илгээсэн `pi-team02` хэмжилтэд K3s agent ажиллаж, replica болон OOM туршилтын дүн гарсан.
- Хэрэглэгчийн зөвшөөрлөөр official installer-оор K3s v1.37.3+k3s1 суулгаж, `k3s-server` node-ийг Ready болгов. Бодит Allocatable, `kubectl top`, system pod RAM-ийг хэмжив.
- Түр CPU HPA probe-ийн image таталт дууссаны дараа VM дээр HPA 1-ээс 4 pod хүртэл өсөв. Нэг snapshot-д CPU target 1740%/50% байв. Энэ нь Pi-д pinned edge workload биш, VM дээрх түр probe юм.
- Нэмэлт зурагт `k3s-server-team02` (WSL2 Docker Desktop) болон `pi-team02`-ийн өөр нэг ажиллуулалтын K3s, pod RSS, Pending, OOMKilled хэмжилтүүд байна. Эдгээрийг өмнөх `cnc302-k3s-server` VM-ийн хэмжилттэй нэг туршилт гэж нэгтгээгүй.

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

### Хүснэгт 8.7 — K3s-ийн санах ойн төсөв ба бодит хэрэглээ

#### (a) `k3s-server-team02` — WSL2 Docker Desktop

| Бүрэлдэхүүн | Requests Mi | Бодит хэрэглээ / тэмдэглэл |
|---|---:|---|
| K3s server | — | Docker stats 516–534 MiB; нэг snapshot 534.3 MiB. K3s-ийн server+agent лавлах утга ≈1428 MiB |
| CoreDNS | 70 | 16 MiB; node `k3s-server-team02` (`10.42.0.4`) |
| metrics-server | 70 | 22 MiB; node `k3s-server-team02` (`10.42.0.2`) |
| local-path-provisioner | — | 9 MiB; node `k3s-server-team02` (`10.42.0.3`) |
| WSL host available | — | 5520 MiB; MemTotal 7833 MiB, swap ашиглалт 1 MiB |

#### (b) Өмнөх `cnc302-k3s-server` VM-ийн тусдаа хэмжилт

| Бүрэлдэхүүн | Requests Mi | Бодит хэрэглээ / тэмдэглэл |
|---|---:|---|
| Server node | — | Ready; 9 CPU, allocatable RAM 3477852 Ki (ойролцоогоор 3396 MiB); `kubectl top` 2253m CPU (25%), 1020Mi RAM (30%) |
| K3s system pods | — | CoreDNS 38m/12Mi; local-path 1m/7Mi; metrics-server 105m/19Mi. Startup үеийн snapshot; Traefik install job CrashLoopBackOff |

#### (c) `pi-team02` — Raspberry Pi 3B+

| Бүрэлдэхүүн | Requests Mi | Limits Mi | Бодит хэмжилт / тайлбар |
|---|---:|---:|---|
| Pi Allocatable (`describe node`) | 954.9 | — | 977864 Ki; reserved=0 гэж тэмдэглэсэн |
| Pi OS | — | — | RSS ойролцоогоор 170–220 MiB; Docker Compose орчны хэмжилт ойролцоогоор 210 MiB |
| `k3s-agent` + containerd | — | — | 284.8 MiB RSS (agent 150.6 + containerd 134.2); cgroup 437 MiB, swap 16.1 MiB |
| `dockerd` | — | — | Docker stats 98.4 MiB |
| Mosquitto | 32 | 96 | `kubectl top` 1–2 MiB; Compose Docker stats 5.67 MiB. Өмнөх давтан sample 5.746–6.391 MiB, CPU 0.05–9.18% |
| edge-agent × 1 | 96 | 160 | Working-set 18–20 MiB, OS RSS 27.7 MiB (TFLite-гүй); Compose stats 24.0 MiB |
| Pi дээрх K3s system pod | 0 | 0 | 0 MiB; зурагт бүх 3 system pod server node дээр байгааг тэмдэглэсэн |
| Нийт pod (N=1) | **128** | **256** | Working-set ойролцоогоор 20–29 MiB (TFLite-гүй); Compose stats ойролцоогоор 29.7 MiB |
| Pi-ийн `free -m` available | — | — | 496 MiB (swap ашиглалт 187 MiB). Compose орчны зурагт 565–618 MiB, swap=0 гэж тэмдэглэсэн |
| Эхний SSH давтан шалгалт | — | — | 954 MiB RAM, available 601–610 MiB, swap 2047 MiB ашиглалт 0; temp 50.5–51.5 °C, throttle 0x0; root диск 18 GiB сул |

### Хүснэгт 8.8 — Pi дээрх replica, scheduling, RSS ба OOM хэмжилт

| edge-agent хувь N | Requests нийлбэр Mi (`32 + 96N`) | Pi Allocatable-д багтах эсэх | Бодит working-set / OS RSS | Pod төлөв | Pi-ийн available | Тайлбар |
|---:|---:|---|---:|---|---:|---|
| 1 | 128 | Тийм (13.4%) | 20 / 29 MiB | Running | 496 MiB | Энгийн суурь төлөв; swap 187 MiB |
| 2 | 224 | Тийм (23.5%) | 40 / 57 MiB | Running | 462 MiB | Ижил `DEVICE_ID`-ээс EMQX online/LWT мөргөлдөөн үүссэн гэж тэмдэглэсэн |
| 3 | 320 | Тийм (33.5%) | 59 / 85 MiB | Running | 453 MiB | `maxReplicas: 3` таазанд хүрсэн; зурагт CPU 195m→800m гэж тэмдэглэсэн |
| 4 | 416 | Тооцоогоор тийм (43.6%) | — | — | — | 4 replica-ийн бодит үр дүн зурагт байхгүй |
| 8 | 800 | Тийм (83.8%) | 147 / 223 MiB | 8/8 Running (TFLite-гүй) | 301 MiB | Swap 187→206 MiB; `vmstat si=4 so=26`; нэг pod 801m, бусад 7 pod бага CPU хэрэглэсэн гэж тэмдэглэсэн |
| 10 (хил) | 992 | Үгүй (954.9 MiB-ээс их) | — | Pending | — | `FailedScheduling`: insufficient memory; мөн нэг node affinity/selector таараагүй |
| OOM туршилт | Limit 160 MiB | — | 175 MiB хүрсэн | OOMKilled (Exit 137) | — | `dmesg`: `CONSTRAINT_MEMCG`, `python3` PID 20894, `oom_score_adj=900` |

Pi дээрх `team02` туршилт N=1,2,3,8,10 болон OOM хязгаарыг хэмжсэн. N=4-ийн бодит үр дүн зурагт байхгүй. VM дээрх тусдаа CPU HPA smoke probe 1-ээс 4 pod хүртэл өсөж, нэг snapshot-д CPU target 1740%/50% болсон нь өөр probe тул Pi-ийн хэмжилттэй нэгтгэхгүй. VM restart-ийн дараа K3s `active`, node `Ready`, түр probe цэвэрлэгдсэн.

Pi дээр N=8 хүртэл 8/8 pod Running байсан ч available RAM 301 MiB болж, swap өссөн. N=10 үед requests нь Pi Allocatable-аас давж Pending болсон. 160 MiB limit-тэй OOM probe 175 MiB хүрээд Exit 137-оор OOMKilled болсон. Ижил `DEVICE_ID`-тай олон агентын давхардлын анхааруулга зурагт үлдсэн.

## 3. Хяналтын асуултын хариулт

1. Fixture дээр `degraded` 3.92 с, `stale` 4.00 с-д илэрсэн. Degraded үед хэсэг төхөөрөмж offline боловч telemetry ирж байна. Stale үед шинэ telemetry тасарсан тул bridge, MQTT, pipeline-ийг шалгана.
2. 20 минутын holdout дундаж абсолют алдаа 4.990 °C. Яг хэдэн минутаас хойш ашиггүйг хэмжилт тогтоохгүй. Температурын горим өөрчлөгдөхөд шугаман экстраполяц хурдан алдана.
3. Нийт хугацааны 99.8% нь LLM generation. Pi нийт 954 MiB RAM-тай байхад Qwen 1.5B-ийн загварын файл дангаараа 986 MB (~940 MiB), дээр нь OS, runtime, KV cache орно.
4. SQL guard тестэд 5 оролт хаагдсан. Prompt-injection тусгай туршилт хийгдээгүй тул халдлага барьсан бодит тоо тодорхойгүй. Guard байхгүй бол хорлонтой SQL унших хүрээг тэлэх, өгөгдөл бичих/устгах эрсдэлтэй.
5. Markdown хашлага арилгах нь LLM-ийн форматтай хариуг parser-т тохируулна. Дараа нь SQL parse, зөвшөөрөгдсөн хүснэгт, read-only шалгалт хийхгүй бол эрсдэлтэй.
6. N=1 requests 128 Mi, limits 256 Mi. Зурагт working-set/OS RSS 20/29 MiB, pod Running, Pi available 496 MiB гэж хэмжсэн. Тусдаа 160 MiB OOM probe 175 MiB хүрээд OOMKilled (Exit 137) болсон.
7. N=8 үед requests 800 Mi (83.8%), 8/8 pod Running, working-set/OS RSS 147/223 MiB, Pi available 301 MiB байсан; swap 187-оос 206 MiB болж өссөн. N=10 requests 992 Mi болж Allocatable-аас даван Pending болсон. N=4-ийн бодит хэмжилт зурагт байхгүй. VM HPA-ийн 4 replica үр дүн тусдаа probe юм.
8. K3s server-ийн минимум 2 CPU, 2 GB RAM. Pi 3B нийт ойролцоогоор 925–954 MiB тул RAM хүрэхгүй. K3s profiling-д Pi 4B server 1588 MiB, x86_64 server+agent 1428 MiB гэж тэмдэглэсэн. `nodeSelector` үгүй бол amd64 VM дээр arm64 дүрс ажиллахгүй, host temperature буруу node-оос уншигдаж, edge хадгалалт буруу node-д байрших эрсдэлтэй.

## 4. Хязгаарлалт ба файлын бүртгэл

Pi-ийн эхний SSH session-д `k3s-agent` unit байгаагүй. Харин хэрэглэгчийн илгээсэн дараагийн `pi-team02` хэмжилтийн зурагт agent/containerd RSS, pod-ийн 1/2/3/8 replica, 10 replica-ийн Pending төлөв, OOMKilled үр дүн болон server-side system pod-уудын хэрэглээ байна. N=4-ийн бодит үр дүн болон зурагт харагдаагүй нэмэлт HPA хугацааны цуваа хэмжигдээгүй. Зурагт байгаа `team02` үр дүнг өмнөх `cnc302` Pi/VM хэмжилтээс тусад нь авч үзсэн.

Өмнөх түр VM HPA probe-ийг устгасны дараа VM-ийг ACPI-аар graceful shutdown хийж дахин асаасан. Дараа нь K3s active, node Ready, HPA resource болон cpu-probe pod/container байхгүйг шалгаж цэвэрлэгээг баталгаажуулсан.

Гаралтын файлууд `lab08/out/` дотор: `twin.json`, `state-*.json`, `forecast-*.json`, `genai-*.json`, `guard-decisions.json`, `k3s-environment.txt`, `k3s-pi-live-20261216.txt`. K3s нэмэлт дүнгийн эх сурвалж нь хэрэглэгчийн энэ тайланд өгсөн хоёр хэмжилтийн зураг. Бусад эх сурвалж: `lab08/README.md`, `lab08/k3s/README.md`, [K3s requirements](https://docs.k3s.io/installation/requirements), [K3s resource profiling](https://docs.k3s.io/reference/resource-profiling), [Kubernetes HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/), [Qwen 2.5 model tags](https://ollama.com/library/qwen2.5/tags).
