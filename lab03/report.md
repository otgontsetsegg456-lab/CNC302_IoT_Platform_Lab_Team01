# Лаб 3 — MQTT 5.0, Unified Namespace ба гурван зам

**Баг:** Team01   **Огноо:** 2026.11.30

**Гишүүд ба хувь нэмэр:**

| Гишүүн | Хийсэн ажил |
|---|---|
| Б.Хишигжаргал | MQTT 5.0, брокерын туршилт |
| М.Содтуяа | LAN, Bridge, QoS хэмжилт |
| Г.Отгонцэцэг | UNS, Sparkplug B, үр дүнгийн боловсруулалт |

**Git commit:** `____________`   **Tag:** `lab03-done`

---



## 0. Хэмжилтийн орчин


| | 🥧 Raspberry Pi 3B | 💻 Зөөврийн компьютер |
|---|---|---|
| Загвар / процессор | Raspberry Pi 3B+, Cortex-A53, 4 цөм | Dell, AMD Ryzen 5 7530U |
| RAM (нийт / боломжтой) | 954 MiB / 488 MiB | 7940 MiB / 6345 MiB (WSL2) |
| OS, цөмийн хувилбар | Debian, 6.18.50+rpt-rpi-v8 | Windows, Ubuntu WSL2, 6.18.33.2 |
| Сүлжээ (кабель / Wi-Fi, хурд) | Ethernet, 100 Mb/s, Full Duplex | Ethernet, 100 Mb/s |
| Хадгалалт (microSD ангилал) | 29.7 GiB microSD, ангилал тодорхойгүй | WSL2 виртуал диск 1 TiB |
| Docker хувилбар | 29.9.2 | 29.8.2 |
---


**Хэмжилтийн өмнөх шалгалт (🥧):**

| Шалгалт | Утга | Хэвийн үү |
|---|---|---|
| `vcgencmd get_throttled` | 0x0 | Тийм |
| `vcgencmd measure_temp` | 41.9°C | Тийм, < 70°C |
| `free -m` → available | 556 MiB | Тийм, > 400 MiB |
| `timedatectl` synchronized | yes | Тийм |
| VS Code сервер таслагдсан уу | Ажиллаж буй процесс байхгүй | Тийм |

---



## 1. Гүйцэтгэсэн ажил

### Алхам 1 — Суурь төлөв

Docker сервисүүдийг асааж, ажиллагааг шалгав.

```bash
cd ~/cnc302/stack
make up
make health
```

Гаралт:

```text
EMQX       200
InfluxDB   200
Grafana    200
Registry   200
```

LAN холболтыг шалгав.

```bash
ping -c 4 192.168.50.1
cat /sys/class/net/eth0/speed
cat /sys/class/net/eth0/duplex
```

Гаралт:

```text
Packet loss: 0%
Average RTT: 1.694 ms
100
full
```

Bridge холболтыг баталгаажуулав.

```bash
cd ~/cnc302/edge
make link
```

Гаралт:

```text
cnc302/shutis/mhts/lab/pi3b-01/bridge/state 1
```

### Алхам 2 — MQTT 5.0-ийн боломжууд

EMQX болон Mosquitto дээр зургаан боломжийг туршив.

```bash
python lab03/mqtt5_features.py --host localhost --expiry 10 expiry
python lab03/mqtt5_features.py --host localhost --count 1000 alias
python lab03/mqtt5_features.py --host localhost reqresp
python lab03/mqtt5_features.py --host localhost --subs 3 --count 300 shared
python lab03/mqtt5_features.py --host localhost --expiry 10 session
python lab03/mqtt5_features.py --host localhost reason
```

Pi дээр ижил командуудыг `$PY` ашиглан ажиллуулсан.

Гаралтын хураангуй:

```text
Message Expiry: өмнө=True, дараа=False
Topic Alias Maximum: EMQX=65535, Mosquitto=10
Request/Response: RTT=51.3 ms / 52.3 ms
Shared Subscription: 100/100/100
Session Expiry: 5/5 → 0/5
Reason Code: DISCONNECT 0x94 (Mosquitto)
```

### Алхам 3 — QoS × зам матриц

```bash
$PY tools/qos_latency.py --path loopback --host localhost --port 1883 \
    --sweep --count 500 --payload 200 --interval 0.01 --csv lab03/out/qos-loopback.csv

$PY tools/qos_latency.py --path lan --host "$CLOUD_HOST" --port 1883 \
    --sweep --count 500 --payload 200 --interval 0.01 --csv lab03/out/qos-lan.csv

$PY tools/qos_latency.py --path bridge --host localhost --port 1883 \
    --sub-host "$CLOUD_HOST" --sub-port 1883 \
    --topic "cnc302/$SITE/$AREA/$LINE/$DEVICE_ID/bench" \
    --sweep --count 500 --payload 200 --interval 0.01 --csv lab03/out/qos-bridge.csv
```

Гаралтын хураангуй:

```text
QoS 1 p99:
Loopback = 3.633 ms
LAN      = 6.874 ms
Bridge   = 7.293 ms
Алдалт = 0%
Давхардал = 0
```

### Алхам 4 — Burst ба Steady урсгал

```bash
$PY tools/qos_latency.py --path lan --host "$CLOUD_HOST" \
    --sweep --count 500 --payload 200 --interval 0 --csv lab03/out/qos-burst.csv

$PY tools/qos_latency.py --path lan --host "$CLOUD_HOST" \
    --qos 1 --count 500 --payload 2000 --interval 0.01 --csv lab03/out/qos-2000b.csv

$PY tools/qos_latency.py --path lan --host "$CLOUD_HOST" \
    --qos 1 --count 500 --interval 0.01 --shared 3 --csv lab03/out/qos-shared3.csv
```

Гаралтын хураангуй:

```text
Burst QoS 1 p50 = 493.884 ms
Steady QoS 1 p50 = 4.589 ms
2000 Б p99 = 7.225 ms
Shared × 3 p99 = 6.619 ms
```

### Алхам 5 — Unified Namespace

Найман виртуал төхөөрөмж ажиллуулав.

```bash
python tools/sim_device.py --target edge --host 192.168.50.2 \
    --devices 8 --interval 1 --lines 3
```

UNS модыг шалгав.

```bash
$PY lab03/uns_tree.py --host localhost --seconds 30 \
    --filter 'cnc302/#' --json lab03/out/uns-before.json \
    | tee lab03/out/uns-before.txt
```

Гаралт:

```text
UNS МОД — 64 өвөрмөц сэдэв
Нийт: 297 мессеж, 33.5 KiB, 9.9 мсж/с
Бүх 64 сэдэв схемд нийцэж байна.
```

Нэршлийн зөрчил шалгав.

```bash
$PY lab03/uns_tree.py --host localhost --seconds 60 --filter '#' \
    | tee lab03/out/uns-violations.txt
```

```bash
mosquitto_pub -h 192.168.50.2 -t 'cnc302/UB/Campus/Line 1/DEV-1/temp' -m '{"t":24}'
mosquitto_pub -h 192.168.50.2 -t 'sensors/room12/temperature' -m '24'
mosquitto_pub -h 192.168.50.2 -t 'cnc302/ub/campus/line01/dev1/telemetry/raw' -m '{}'
```

Гаралтын хураангуй:

```text
Нийт сэдэв: 67
Зөв сэдэв: 64
Зөрчил: 3
```

Strict mode шалгав.

```bash
$PY lab03/uns_tree.py --host localhost --seconds 20 --strict --prefix cnc302
echo "гарах код: $?"
```

Гаралт:

```text
Бүх 66 сэдэв схемд нийцэж байна.
гарах код: 0
```

Багийн UNS схемийг үүсгэв.

```bash
code lab03/uns-schema.md
ls -lh lab03/uns-schema.md
```

Гаралт:

```text
3.4K lab03/uns-schema.md
```

### Алхам 6 — Sparkplug B

Ажиглагч болон зангилаа ажиллуулав.

```bash
python lab03/sparkplug_lite.py monitor --host localhost --seconds 90 \
    | tee lab03/out/sp-monitor-1.txt
```

```bash
python lab03/sparkplug_lite.py node --host localhost --devices 3 \
    --seconds 60 --interval 1
```

Гаралтын хураангуй:

```text
NBIRTH: 1
DBIRTH: 3
DDATA: 180
NDEATH: 1
Танигдсан alias: 7
```

Дарааллын тасалдал болон Deadband туршив.

```bash
python lab03/sparkplug_lite.py node --host localhost --devices 2 --seconds 30 --drop-seq 5
python lab03/sparkplug_lite.py node --host localhost --devices 3 --seconds 30 --deadband 0
python lab03/sparkplug_lite.py node --host localhost --devices 3 --seconds 30 --deadband 0.5
```

Гаралт:

```text
DDATA: 239
Дарааллын тасалдал: 1
Хүлээсэн seq=8, ирсэн seq=9
Deadband 0: 90 DDATA
Deadband 0.5: 90 DDATA
```

Гэнэтийн салалт туршив.

```bash
python lab03/sparkplug_lite.py node --host localhost --devices 2 --seconds 300 &
sleep 15; date +%T; kill -9 %1
```

```bash
python lab03/sparkplug_lite.py node --host localhost --devices 2 --seconds 300 &
sleep 15; date +%T; kill -STOP %1
```

Гаралтын хураангуй:

```text
kill -9: NDEATH < 1 секунд
kill -STOP: NDEATH = 45 секунд
```

Sparkplug угтвар Bridge-ээр дамжих эсэхийг шалгав.

```bash
mosquitto_sub -h localhost -t 'spBv1.0/#' -v -W 20
```

```bash
$PY lab03/sparkplug_lite.py node --host localhost --devices 2 --seconds 15
```

Гаралт:

```text
Pi: Нийт 30 DDATA илгээв.
Ubuntu: Timed out
```

### Алхам 7 — Багийн шийдвэр

Хэмжилтийн үр дүнд үндэслэн QoS 1, Topic Alias, 10 секундын Message Expiry болон 2000 Б ачааллын хэмжээг сонгов.

---

## 2. Хэмжилтийн үр дүн


### Хүснэгт 3.1 — Эхлэлийн төлөв

| Хэмжигдэхүүн | Утга | Тэмдэглэл |
|---|---|---|
| Pi MemAvailable (MiB) | 488 MiB | Эхлэлийн хэмжилт |
| Pi температур (°C) / get_throttled | 47.2°C / 0x0 | Хэвийн |
| bridge/state | 1 | Холбогдсон |
| Үүл дээр харагдаж буй сувгууд | telemetry / health | EMQX дээр баталгаажсан |
| CLOUD_HOST | 192.168.50.1 | LAN IP хаяг |
| SITE/AREA/LINE/DEVICE_ID | shutis/mhts/lab/pi3b-01 | Team01 |

### Хүснэгт 3.2 — MQTT 5.0-ийн боломжууд

| Боломж | Ямар асуудлыг шийдэв | 3.1.1-д хэрхэн шийддэг байсан | EMQX (💻) үр дүн | Mosquitto (🥧) үр дүн | Бидний төсөлд |
|---|---|---|---|---|---|
| Message Expiry | Хуучирсан мессеж устгах | Програмын түвшинд хугацаа шалгах | 10 с, өмнө=True, дараа=False | 10 с, өмнө=True, дараа=False | Хуучирсан телеметр устгах |
| Topic Alias | Сэдвийн нэрийн хэмжээг багасгах | Богино topic ашиглах | Max=65535, 0.19 с | Max=10, 0.70 с | Сүлжээний ачаалал бууруулах |
| Request/Response | Хүсэлт, хариуг холбох | Topic, ID гараар үүсгэх | RTT=51.3 мс, Match=True | RTT=52.3 мс, Match=True | Төхөөрөмжийн төлөв асуух |
| Shared Subscription | Ачаалал хуваарилах | Гадаад load balancer | 100/100/100, 0% хазайлт | 100/100/100, 0% хазайлт | Зэрэгцээ боловсруулалт |
| Session Expiry | Сесс хадгалах хугацааг удирдах | Clean Session=False | 5/5 → 0/5 | 5/5 → 0/5 | Түр тасалдлаас сэргээх |
| Reason Code | Алдааны шалтгаан мэдээлэх | Хязгаарлагдмал код | Success, Granted QoS 2 | Success, DISCONNECT 0x94 | Алдаа оношлох |

**Дүгнэлт:** Хоёр брокер дээр MQTT 5.0-ийн зургаан боломж хэвийн ажилласан.

### Хүснэгт 3.3 — Topic Alias-ийн хэмнэлт

**EMQX**

| Горим | Сэдвийн урт (Б) | Мессеж | Тоолуурын зөрүү (Б) | Нэг мессежид (Б) | Скриптийн онолын утга (Б) |
|---|---:|---:|---:|---:|---:|
| Alias-гүй | 88 | 1000 | 106033 | 106.033 | 106000 |
| Alias-тай | 88 | 1000 | 21125 | 21.125 | 21088 |
| Хэмнэлт % | Хамаарахгүй | Хамаарахгүй | 80.08% | 80.08% | 80.1% |

**Mosquitto**

| Горим | Сэдвийн урт (Б) | Мессеж | Тоолуурын зөрүү (Б) | Нэг мессежид (Б) | Скриптийн онолын утга (Б) |
|---|---:|---:|---:|---:|---:|
| Alias-гүй | 88 | 1000 | 106084 | 106.084 | 106000 |
| Alias-тай | 88 | 1000 | 21199 | 21.199 | 21088 |
| Хэмнэлт % | Хамаарахгүй | Хамаарахгүй | 80.02% | 80.02% | 80.1% |

**Тооцоо:**

- EMQX: (106033 − 21125) / 106033 × 100 = 80.08%.
- Mosquitto: (106084 − 21199) / 106084 × 100 = 80.02%.

**Дүгнэлт:** Topic Alias ашиглахад өгөгдлийн хэмжээ ойролцоогоор 80%-иар буурсан. Онолын зөрүү нь нэмэлт MQTT пакеттай холбоотой.

### Хүснэгт 3.4 — QoS × зам

500 мессеж, 200 Б, interval = 0.01 секунд.

| Зам | QoS | p50 (мс) | p95 (мс) | p99 (мс) | max (мс) | Алдалт % | Давхардал | Хүлээн авалт (мсж/с) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| loopback | 0 | 1.659 | 2.682 | 5.170 | 33.908 | 0 | 0 | 95.1 |
| loopback | 1 | 2.076 | 3.058 | 3.633 | 6.821 | 0 | 0 | 94.5 |
| loopback | 2 | 3.662 | 5.892 | 7.980 | 11.279 | 0 | 0 | 94.9 |
| lan | 0 | 30.784 | 53.462 | 58.191 | 66.622 | 0 | 0 | 95.4 |
| lan | 1 | 4.589 | 5.804 | 6.874 | 11.001 | 0 | 0 | 94.6 |
| lan | 2 | 8.957 | 17.398 | 18.333 | 55.259 | 0 | 0 | 93.8 |
| bridge | 0 | 32.095 | 55.314 | 68.456 | 90.786 | 0 | 0 | 92.0 |
| bridge | 1 | 4.402 | 5.632 | 7.293 | 21.866 | 0 | 0 | 95.1 |
| bridge | 2 | 5.701 | 6.741 | 8.876 | 11.349 | 0 | 0 | 94.8 |



Нийт 500 мессеж туршихад бүх хувилбарт мессежийн алдагдал 0% байсан. QoS 1 нь LAN орчинд p99 саатал 6.874 мс буюу хамгийн бага үзүүлэлттэй байв.

**Дүгнэлт:** Бүх хэмжилт алдагдалгүй байсан. QoS 1 нь хамгийн бага p99 сааталтай байв.

### Хүснэгт 3.5 — Тэсрэлт ба тогтвортой урсгал

Зам = LAN.

| Горим | QoS | p50 (мс) | p99 (мс) | Илгээх хурд (мсж/с) | Хүлээн авалт (мсж/с) |
|---|---:|---:|---:|---:|---:|
| burst (interval 0) | 0 | 144.130 | 197.237 | 7218.8 | 1919.9 |
| burst | 1 | 493.884 | 618.097 | 4358.6 | 721.5 |
| burst | 2 | 582.095 | 1084.233 | 8445.1 | 441.0 |
| steady (interval 0.01) | 0 | 30.784 | 58.191 | 95.2 | 95.4 |
| steady | 1 | 4.589 | 6.874 | 94.3 | 94.6 |
| steady | 2 | 8.957 | 18.333 | 94.3 | 93.8 |

**Burst / Steady p50 харьцаа (QoS 1):**

493.884 / 4.589 = 107.62 дахин.

**Шалтгаан:** Burst горимд мессежүүд дараалалд хуримтлагдаж, хүлээлгийн хугацаа нэмэгдсэн.

### Хүснэгт 3.6 — Ачаалал ба хуваалцсан захиалгын нөлөө

QoS 1, Steady.

| Тохиргоо | p50 (мс) | p99 (мс) | Хүлээн авалт (мсж/с) | Тэмдэглэл |
|---|---:|---:|---:|---|
| 200 Б, энгийн захиалга | 4.589 | 6.874 | 94.6 | Хүснэгт 3.4-өөс |
| 2000 Б, энгийн захиалга | 4.825 | 7.225 | 94.8 | Алдалт 0% |
| 200 Б, shared × 3 | 4.163 | 6.619 | 95.7 | Алдалт 0%, дараалал баталгаажаагүй |

**p99 саатлын өсөлт:**

(7.225 − 6.874) / 6.874 × 100 = 5.11%.

**Дүгнэлт:** Ачаалал 10 дахин нэмэгдэхэд p99 саатал 5.11%-иар өссөн.

### Алхам 4.4 — Ethernet ба USB зурвасын туршилт

| Нөхцөл | p50 (мс) | p99 (мс) | Дүгнэлт |
|---|---:|---:|---|
| USB сул | 4.589 | 6.874 | Суурь хэмжилт |
| USB рүү бичиж байхад | 3.804 | 6.007 | Алдалт 0%, throttle 0x0 |

p99 өөрчлөлт: (6.007 − 6.874) / 6.874 × 100 = −12.61%.

**Дүгнэлт:** USB ачаалалтай үед p99 саатал 12.61%-иар буурсан.

### Хүснэгт 3.7 — Багийн UNS схем

| Суваг | Чиглэл | QoS | Retained | Гүүрээр дамжих уу (out/in/үгүй) | Жишээ сэдэв |
|---|---|---:|---|---|---|
| telemetry | Ирмэг → Үүл | 1 | Үгүй | out | cnc302/shutis/mhts/lab/pi3b-01/telemetry |
| health | Ирмэг → Үүл | 0 | Үгүй | out | cnc302/shutis/mhts/lab/pi3b-01/health |
| status | Ирмэг → Үүл | 1 | Тийм | out | cnc302/shutis/mhts/lab/pi3b-01/status |
| anomaly | Ирмэг → Үүл | 1 | Үгүй | out | cnc302/shutis/mhts/lab/pi3b-01/anomaly |
| bridge/state | Ирмэг → Үүл | 1 | Тийм | out | cnc302/shutis/mhts/lab/pi3b-01/bridge/state |
| cmd | Үүл → Ирмэг | 1 | Үгүй | in | cnc302/shutis/mhts/lab/pi3b-01/cmd |
| config | Үүл → Ирмэг | 1 | Тийм (санал) | in | cnc302/shutis/mhts/lab/pi3b-01/config |
| ota/* | Хоёр тал | 1 | Үгүй (санал) | out/in | cnc302/shutis/mhts/lab/pi3b-01/ota/status |


### Хүснэгт 3.8 — Sparkplug B-гийн ажиглалт

| Үзүүлэлт | Үр дүнгийн тайлбар |
|---|---|
| NBIRTH – 4 метрик | Төхөөрөмж өөрийн 4 мэдээллийг зарласан. |
| DDATA – Alias | Мэдээлэл бүрт нэрийг бүтнээр нь явуулахгүй, товчилсон дугаар ашигласан. |
| Дарааллын тасалдал | 8 дахь мессеж ирэх ёстой байтал 9 ирсэн. Тасалдлыг илрүүлсэн. |
| `kill -9` – 1 секундээс бага | Төхөөрөмжийг хүчээр унтраахад шууд салсныг мэдсэн. |
| `kill -STOP` – 45 секунд | Төхөөрөмжийг түр зогсооход салсныг мэдэх гэж 45 секунд хүлээсэн. |
| Deadband – 90 / 90 | Хоёр тохиргоонд мессежийн тоо адил байсан. |
| Хэмнэлт – 0% | Deadband ашиглаад мессеж хэмнэж чадаагүй. |
| Bridge – Timed out | Гүүр Sparkplug-ийн мэдээллийг дамжуулаагүй. |

**Deadband-ийн хэмнэлт:**

(90 − 90) / 90 × 100 = 0%.

**Дүгнэлт:** Дарааллын тасалдал болон гэнэтийн салалтыг илрүүлсэн. Bridge нь Sparkplug угтварыг дамжуулаагүй.

### Хүснэгт 3.9 — Багийн протоколын шийдвэр

| Шийдвэр | Сонголт | Тоон үндэслэл (аль хүснэгт, ямар тоо) |
|---|---|---|
| Телеметрийн QoS | QoS 1 | Хүснэгт 3.4: Bridge p99=7.293 мс, алдалт 0% |
| Тушаалын (cmd) QoS | QoS 1 | Хүснэгт 3.4: 500/500 мессеж, давхардал 0 |
| Дохиоллын (anomaly) QoS | QoS 1 | Хүснэгт 3.4: Bridge p99=7.293 мс, QoS 2=8.876 мс |
| Session Expiry Interval | 60 секунд (санал) | Хүснэгт 3.2: 10 секундын тохиргоотой туршилтад 5/5 мессеж сэргэсэн |
| Message Expiry (телеметр) | 10 секунд | Хүснэгт 3.2: 10 секундын хугацаа зөв ажилласан |
| Topic Alias хэрэглэх үү | Тийм | Хүснэгт 3.3: EMQX 80.08%, Mosquitto 80.02% |
| Ачааллын дээд хэмжээ (Б) | 2000 Б (санал) | Хүснэгт 3.6: p99=7.225 мс, өсөлт 5.11% |
| Sparkplug B хэрэглэх үү | Одоогоор үгүй | Хүснэгт 3.8: 1 тасалдал илрүүлсэн, Bridge дамжуулаагүй |

**Дүгнэлт:** Багийн төсөлд QoS 1, Topic Alias болон UNS схем ашиглахаар сонгов.



---

## 3. Дүгнэлт


Лабораторийн ажлаар MQTT 5.0-ийн зургаан боломжийг EMQX болон Mosquitto брокер дээр амжилттай туршсан. Гурван замын хэмжилтэд мессежийн алдагдал, давхардал гараагүй бөгөөд QoS 1-ийн p99 саатал 3.633–7.293 мс байсан тул багийн төсөлд ашиглахаар сонгосон. Topic Alias ашигласнаар өгөгдлийн хэмжээ 80% орчим буурсан. Burst горимын саатал Steady горимоос QoS 1 дээр 107.62 дахин их байсан тул тогтмол интервалтай дамжуулалт тохиромжтой гэж үзэв. Өгөгдлийн хэмжээг 10 дахин нэмэгдүүлэхэд саатал ердөө 5.11%-иар өссөн. UNS шалгалтаар 3 зөрчлийг бүрэн илрүүлж, 66/66 сэдэв шаардлага хангасан. Иймд багийн төсөлд QoS 1, Topic Alias, тогтмол интервалтай дамжуулалт болон нэгдсэн UNS нэршлийн схем ашиглахаар шийдвэрлэв.


---

## 4. Хяналтын асуултын хариулт

### 1. LAN ба Loopback-ийн хурдны ялгаа

- **1.89 дахин:** LAN сүлжээгээр дамжуулахад Loopback-оос удаан байна.
- **3.241 мс:** Хоёр хэмжилтийн саатлын зөрүү.
- Сүлжээ болон EMQX брокерын нөлөөг тусад нь шууд тогтоох боломжгүй.

**Тайлбар:** LAN-аар дамжихад сүлжээний нэмэлт саатал үүсдэг. Үүнийг ижил брокер дээр хоёр замыг харьцуулж хэмжсэн.

### 2. p99/p50 харьцаа ба SLA

- **3.12:** Loopback QoS 0 дээр хамгийн их зөрүү гарсан.
- **6 мс:** Хүсэлтийн 95%-ийг энэ хугацаанд багтаах эхний зорилт болгосон.
- p50 нь зөвхөн хүсэлтийн 50%-ийн үзүүлэлт учраас SLA-д тохиромжгүй.

**Тайлбар:** p99 болон p95 нь удаан хариу өгч байгаа хүсэлтүүдийг илүү сайн харуулдаг учраас SLA-д ашиглана.

### 3. QoS 2 ба QoS 1-ийн ялгаа

- Loopback: 2.20 дахин удаан.
- LAN: 2.67 дахин удаан.
- Bridge: 1.22 дахин удаан.
- QoS 2 нь илүү найдвартай хүргэлтийн баталгаатай боловч нэмэлт боловсруулалт шаарддаг.

**Тайлбар:** QoS 2 нь мессежийг яг нэг удаа хүргэх баталгаатай. Гэхдээ нэмэлт баталгаажуулалттай учраас удаан байдаг. Bridge замд энэ баталгаа хадгалагдахгүй.

### 4. Burst ба Steady горим

- QoS 0: 4.68 дахин.
- QoS 1: 107.62 дахин.
- QoS 2: 64.99 дахин.
- Burst үед олон мессеж нэг дор ирж, дараалал үүсдэг.

**Тайлбар:** Steady нь мессежийг тогтмол хугацаанд илгээдэг бол Burst нь бөөнөөр илгээдэг. Тиймээс Burst-ийн саатлыг брокерын дан гүйцэтгэл гэж үзэж болохгүй.

### 5. Өгөгдлийн хэмжээ нэмэгдэхэд

- 200 байтаас 2000 байт болоход p99 саатал **5.11%** өссөн.
- Мессежийн боловсруулалтын тогтмол зардал нөлөөлсөн байж болно.
- Дараагийн лабораторид өгөгдлийн хэмжээ, давтамж, протоколын нэмэлт хэмжээг тооцно.

**Тайлбар:** Өгөгдлийн хэмжээг 10 дахин нэмэгдүүлэхэд саатал бага буюу 5.11%-иар өссөн.

### 6. Төхөөрөмжийн салалтыг илрүүлэх

- `kill -9`: 1 секундээс бага хугацаанд илрүүлсэн.
- `kill -STOP`: 45 секунд болсон.
- Учир нь нэг нь холболтыг шууд хаадаг, нөгөө нь холболтыг нээлттэй хэвээр үлдээдэг.
- Keepalive-ийг 3 секунд болгож тохируулбал ойролцоогоор 4.5 секундэд илрүүлнэ.
- 1000 төхөөрөмжийн ачаалал: 10.67 kb/s.

**Тайлбар:** Төхөөрөмж гэнэт унтрах болон түр зогсох үед салалтыг мэдэх хугацаа ялгаатай. 5 секундэд илрүүлэхийн тулд Keepalive тохиргоог багасгана.

### 7. UNS шалгалтын үр дүн

- 67 сэдвээс 3 буруу нэршлийг илрүүлсэн.
- Strict mode дээр 66 сэдэв бүгд зөв гарсан.
- Схем болон шалгагчийг өөрчлөх шаардлагагүй.
- CI-д оруулснаар алдааг эрт илрүүлнэ.
- Харин шинэ зөв сэдвийг буруу гэж тэмдэглэх эрсдэлтэй.

**Тайлбар:** UNS шалгагч буруу нэршлүүдийг илрүүлж чадсан. CI-д оруулснаар нэршлийн алдааг хөгжүүлэлтийн явцад эрт засах боломжтой.

---


## 5. Тулгарсан асуудал ба шийдэл

| Асуудал | Шалтгаан | Шийдсэн арга | Хугацаа |
|---|---|---|---|
| Bridge холбогдохгүй байсан | CLOUD_HOST хуучин IP хаягтай | IP-г 192.168.50.1 болгон шинэчилсэн | 11.30 |
| LAN холболт ажиллахгүй байсан | IP тохиргоо хийгдээгүй | Тогтмол IP хаяг тохируулсан | 11.30 |
| SSH холболт тасарсан | Pi дахин ассан | LAN IP болон SSH түлхүүрээр холбогдсон | 11.30 |
| QoS 0-ийн саатал өндөр гарсан | Нарийн шалтгаан тогтоогоогүй | Бодит хэмжилтийг хадгалсан | 11.30 |
| UNS нэршлийн 3 зөрчил | Зориудаар буруу сэдэв үүсгэсэн | Strict mode ашиглан шалгасан | 11.30 |
| Sparkplug өгөгдөл дамжаагүй | Bridge дүрэмд spBv1.0/# байхгүй | Төслийн энэ шатанд ашиглахгүй байхаар шийдсэн | 11.30 |

---
## 6. Ашигласан эх сурвалж

- CNC302 — Лаборатори 3-ын удирдамж.
- MQTT 5.0 стандарт — https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
- EMQX Documentation — https://docs.emqx.com/
- Mosquitto Documentation — https://mosquitto.org/documentation/
- Raspberry Pi Documentation — https://www.raspberrypi.com/documentation/
- Sparkplug Specification — https://sparkplug.eclipse.org/
- ChatGPT — 2026.11.26–2026.11.30-нд командын тайлбар, алдаа засвар, хэмжилтийн тооцоо болон тайлан боловсруулахад ашигласан. 

---

## 7. Хэмжилтийн файлууд

`lab03/out/` хавтас дахь хэмжилтийн файлууд:

- `01-edge.txt`
- `alias-bytes-emqx.txt`
- `alias-bytes-mosq.txt`
- `f-alias-emqx.txt`
- `f-alias-mosq.txt`
- `f-expiry-emqx.txt`
- `f-expiry-mosq.txt`
- `f-reason-emqx.txt`
- `f-reason-mosq.txt`
- `f-reqresp-emqx.txt`
- `f-reqresp-mosq.txt`
- `f-session-emqx.txt`
- `f-session-mosq.txt`
- `f-shared-emqx.txt`
- `f-shared-mosq.txt`
- `qos-2000b.csv`
- `qos-bridge.csv`
- `qos-burst.csv`
- `qos-lan.csv`
- `qos-loopback.csv`
- `qos-shared3.csv`
- `sp-monitor-1.txt`
- `sp-monitor-2.txt`
- `sp-monitor-3.txt`
- `stack-edge-20261126-162849.csv`
- `sysinfo-edge-20261126-162849.txt`
- `uns-before.json`
- `uns-before.txt`
- `uns-violations.txt`
- `qos-lan-usbload.csv`
Нийт: 30 файл, 176 KiB.

---
