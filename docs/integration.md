# เชื่อมต่อกับระบบรับสมัครของมหาวิทยาลัย

แพลตฟอร์มไม่ได้เป็นระบบรับสมัครตัวจริง ใบสมัครที่ผู้สมัครกดยืนยันจะถูกส่งต่อไปยังระบบของมหาวิทยาลัยผ่าน HTTP API
ตามสัญญาข้างล่าง ตอนพัฒนาใช้ `spu/mock_admissions.py` แทนระบบจริง

## เลือกปลายทาง (`.env`)

| ค่า | ความหมาย |
|---|---|
| `ADMISSIONS_BACKEND=local` | เก็บและพิจารณาใบสมัครในแพลตฟอร์มนี้ เจ้าหน้าที่เปลี่ยนสถานะที่ `/staff/applications` |
| `ADMISSIONS_BACKEND=http` | ส่งไประบบจริงที่ `ADMISSIONS_API_URL` ด้วย `ADMISSIONS_API_KEY` หน้าเจ้าหน้าที่เป็นแบบดูอย่างเดียว |

## ลำดับการทำงาน

1. ผู้สมัครกดยืนยันบนเว็บ: ใบสมัครเป็น `submitted` และเพิ่มแถวใน `outbox_events` ใน transaction เดียวกัน
   (ระบบปลายทางล่มอยู่ ใบสมัครก็ไม่หาย)
2. `worker` อ่าน outbox ด้วย `FOR UPDATE SKIP LOCKED` (รันหลายตัวพร้อมกันได้) แล้วเรียก `POST /applications`
3. สำเร็จ: เก็บ `reference` ไว้ที่ `applications.external_ref` สถานะเป็น `received` และล้างข้อมูลส่วนบุคคลออกจาก outbox
4. ล้มเหลวชั่วคราว (เครือข่าย, 429, 5xx): ลองใหม่แบบ backoff 10 วินาที เพิ่มเป็นสองเท่า สูงสุด 1 ชั่วโมง
   ครบ `OUTBOX_MAX_ATTEMPTS` แล้วเป็น `failed`
5. ถูกปฏิเสธ (4xx อื่น): เป็น `failed` ทันที ผู้ดูแลดูและกดส่งซ้ำได้ที่ `/admin/integration`
6. ทุก `STATUS_SYNC_S` วินาที worker เรียก `GET /applications/{reference}` เพื่อดึงสถานะกลับมาแสดงให้ผู้สมัคร

## สัญญา API ที่ระบบรับสมัครต้องมี

ทุกคำขอมี `Authorization: Bearer <ADMISSIONS_API_KEY>` ใช้ HTTPS ใน production

### `POST /applications`

Header `Idempotency-Key: spu-app-<application_id>` ส่งซ้ำด้วย key เดิมต้องได้ reference เดิม ไม่สร้างใบซ้ำ

```json
{
  "application_id": 42,
  "submitted_at": "2027-01-15T03:20:00Z",
  "applicant": {"full_name": "...", "email": "...", "school": "...", "gpa": "3.40", "phone": "..."},
  "program": {"code": "computer-engineering", "name_th": "วิศวกรรมคอมพิวเตอร์"},
  "round": {"id": 1, "name": "รอบ Portfolio"},
  "consent": {"purpose": "admission", "version": "2027-01"}
}
```

ตอบ `201` (หรือ `200` เมื่อซ้ำ): `{"reference": "ADM-2027-000001", "status": "received"}`

### `GET /applications/{reference}`

ตอบ `200`: `{"reference": "...", "status": "received|in_review|accepted|rejected|waitlisted|cancelled", "note": "ข้อความถึงผู้สมัคร"}`

| สถานะระบบจริง | สถานะในแพลตฟอร์ม |
|---|---|
| received | received (ระบบรับสมัครได้รับแล้ว) |
| in_review | under_review (กำลังพิจารณา) |
| accepted / rejected / waitlisted / cancelled | ชื่อเดียวกัน |

### รหัสตอบกลับ

| รหัส | แพลตฟอร์มทำอะไร |
|---|---|
| 2xx | สำเร็จ |
| 429, 5xx, เครือข่ายล่ม, timeout | ลองใหม่ภายหลัง |
| 4xx อื่น | หยุด แสดงใน `/admin/integration` |

## เปลี่ยนไปใช้ระบบจริง

1. ตั้ง `ADMISSIONS_API_URL`, `ADMISSIONS_API_KEY` ของระบบจริง
2. ลบ service `mock-admissions` ออกจาก `docker-compose.yml`
3. `docker compose up -d` แล้วดูที่ `/admin/integration` ว่ารายการส่งสำเร็จ

ถ้าระบบจริงใช้รูปแบบอื่น (SOAP, ฐานข้อมูลตรง, ไฟล์) ให้เขียน class ใหม่ใน `spu/integrations/admissions.py`
ที่มี `submit()` และ `fetch_status()` แบบเดียวกับ `HttpBackend` ส่วนอื่นไม่ต้องแก้

## ระบบ embedding

`EMBEDDING_PROVIDER=ngram` ทำงานออฟไลน์ ถ้าต้องการความแม่นยำสูงขึ้นใช้ `openai` (API แบบ OpenAI-compatible ใดก็ได้
ที่รองรับ `dimensions=384`) แล้วรัน `docker compose exec web python -m spu.manage reindex`
