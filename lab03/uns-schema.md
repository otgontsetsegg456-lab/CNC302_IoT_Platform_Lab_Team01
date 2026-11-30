# Team01 — Unified Namespace схем

## 1. UNS шатлал

`cnc302/<site>/<area>/<line>/<device>/<channel>`

- Prefix: cnc302 — IoT платформын угтвар
- Site: shutis — ШУТИС
- Area: mhts — Мэдээлэл, холбооны технологийн сургууль
- Line: lab — лаборатори
- Device: pi3b-01 — Raspberry Pi төхөөрөмж
- Channel: өгөгдлийн төрөл

## 2. Сэдвийн жишээнүүд

1. `cnc302/shutis/mhts/lab/pi3b-01/telemetry`
2. `cnc302/shutis/mhts/lab/pi3b-01/health`
3. `cnc302/shutis/mhts/lab/pi3b-01/status`
4. `cnc302/shutis/mhts/lab/pi3b-01/anomaly`
5. `cnc302/shutis/mhts/lab/pi3b-01/bridge/state`
6. `cnc302/shutis/mhts/lab/pi3b-01/cmd`
7. `cnc302/shutis/mhts/lab/pi3b-01/config`
8. `cnc302/shutis/mhts/lab/pi3b-01/ota/status`
9. `cnc302/shutis/mhts/line01/dev0000/telemetry`
10. `cnc302/shutis/mhts/line02/dev0001/status`
11. `cnc302/shutis/mhts/line03/dev0002/telemetry`

## 3. Сувгийн тохиргоо

| Суваг | Чиглэл | QoS | Retained |
|---|---|---|---|
| telemetry | Edge → Cloud | 1 | No |
| health | Edge → Cloud | 0 | No |
| status | Edge → Cloud | 1 | Yes |
| anomaly | Edge → Cloud | 1 | No |
| bridge/state | Edge → Cloud | 1 | Yes |
| cmd | Cloud → Edge | 1 | No |
| config | Cloud → Edge | 1 | Yes (санал) |
| ota/* | Bidirectional | 1 | No (санал) |

## 4. Retained мессеж

Status болон bridge/state сувгийг retained байдлаар хадгална. Ингэснээр шинээр холбогдсон захиалагч төхөөрөмж болон гүүрийн хамгийн сүүлийн төлөвийг шууд мэдэх боломжтой.

Status суваг нь LWT ашиглана. Telemetry болон anomaly сувгийг retained болгохгүй. Config сувгийг retained болгохыг санал болгож байна.

## 5. Bridge тохиргоо

- topic cnc302/shutis/# out 1
- topic cnc302/shutis/mhts/lab/+/cmd in 1
- topic cnc302/shutis/mhts/lab/+/config in 1
- topic cnc302/shutis/mhts/lab/+/ota/# in 1

Тушаал cmd сувгаар үүлнээс ирмэг рүү дамжина. Тушаалын хариуг event эсвэл status сувгаар дамжуулахыг санал болгож байна. Эдгээр нь гүүрийн out дүрэмд багтана. Тусгай хариулах ажиллагааг нэмэлтээр хэрэгжүүлж шалгана.

## 6. Өргөтгөх боломж

Шинэ site, area, line болон device нэмэхэд үндсэн UNS нэршлийн бүтэц өөрчлөгдөхгүй. Шинэ site нэмэх үед гүүрийн дамжуулах дүрмийг өргөтгөнө.

## 7. UNS шалгалтын үр дүн

- Эхний шалгалт: 64/64 зөв сэдэв.
- Зөрчлийн туршилт: 67 сэдвээс 3 зөрчил илрүүлсэн.
- Strict mode: 66/66 зөв сэдэв.
- Exit code: 0.

Хэмжилтийн bench сувгийг үйлдвэрлэлийн UNS схемд нэмэхгүй. Туршилтын өгөгдлийг үйлдвэрлэлийн үндсэн өгөгдлөөс тусгаарлана. Гүүрээр хэмжилт хийх шаардлагатай үед bench сувгийг түр ашиглана.