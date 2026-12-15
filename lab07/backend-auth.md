# Лаб 7 - Дэд үйлчилгээний танилт

Нэмэлт Compose тохиргоо `stack/docker-compose.lab07-auth.yml` нь InfluxDB-ийн Bearer баталгаажуулалтыг асааж, бүртгэлд унших болон удирдах тусдаа токен шаардана. Бүртгэлийн унших токен зөвхөн `GET /devices`, `GET /firmware` замд хүчинтэй. GraphQL нь бүртгэлийн унших токеныг ашиглана. Хостоос өгөгдлийн сан болон бүртгэлд зөвхөн `127.0.0.1`-ээр холбогдоно.

## Ажиллуулах

1. `stack/.env`-д `REGISTRY_READ_TOKEN` болон `REGISTRY_ADMIN_TOKEN` гэсэн хоёр өөр санамсаргүй утга хадгал. Утга тус бүрийг `python -c "import secrets; print(secrets.token_urlsafe(32))"` командаар тусад нь үүсгэнэ.
2. `stack` хавтсаас InfluxDB-г нэмэлт тохиргоотой эхлүүл.

   ```sh
   docker compose -f docker-compose.yml -f docker-compose.lab07-auth.yml --profile core up -d influxdb
   ```

3. Өмнө үүсгэсэн InfluxDB токен байвал ашиглана. Шинэ сангийн анхны operator токеныг доорх командаар үүсгэж `stack/.env` дахь `INFLUX_TOKEN`-д хадгал.

   ```sh
   docker compose -f docker-compose.yml -f docker-compose.lab07-auth.yml exec influxdb influxdb3 create token --admin
   ```

4. Бусад үйлчилгээг дахин барьж асаа.

   ```sh
   docker compose -f docker-compose.yml -f docker-compose.lab07-auth.yml \
     --profile core --profile pipeline --profile app up -d --build
   ```

5. Node-RED-д өмнө нь импортолсон flow байвал `lab05/flows/nodered-pipeline.json`-ийн шинэ хувилбарыг ашигла. Шинэ flow нь `INFLUX_TOKEN` орчны хувьсагчаас Bearer толгой үүсгэнэ. Grafana provisioning мөн энэ хувьсагчийг уншина. Бүртгэлд шууд удирдлагын хүсэлт явуулахад admin токеныг хэрэглэнэ.

InfluxDB 3.2 Core профайл нь InfluxDB-с олгосон operator токеноор ажиллана. Нууц утгуудыг Git-д оруулахгүй.

Эх сурвалж. [InfluxDB 3 Core Bearer баталгаажуулалт](https://docs.influxdata.com/influxdb3/core/api/authentication/) · [InfluxDB 3 Core operator токен](https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/create/).
