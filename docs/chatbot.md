# แชทบอทตอบคำถาม (`/chat`)

ขั้นตอนตอบ: ค้นฐานความรู้ (hybrid search เดียวกับหน้า `/search` และ MCP) เอา 4 ข้อความที่ตรงที่สุดให้โมเดลภาษาเรียบเรียง
คำตอบต้องอ้างแหล่ง `[1]` และตอบจากข้อมูลในระบบเท่านั้น ถ้าไม่ได้ตั้งโมเดลหรือโมเดลล่ม ระบบแสดงข้อความที่ค้นเจอแทน หน้าเว็บจึงใช้ได้เสมอ

ใช้ API แบบ OpenAI-compatible ได้ทุกเจ้า ตั้งค่าด้วย environment:

| ตัวแปร | ความหมาย |
|---|---|
| `CHAT_PROVIDER` | `none` (ค่าเริ่มต้น) / `groq` / `ollama` / `openai` |
| `CHAT_API_KEY` | key ของผู้ให้บริการ (Ollama ไม่ต้องใช้) |
| `CHAT_MODEL` | ว่าง = ค่าเริ่มต้น: groq `llama-3.3-70b-versatile`, ollama `qwen2.5:3b`, openai `gpt-4o-mini` |
| `CHAT_BASE_URL` | ว่าง = ค่าเริ่มต้นของผู้ให้บริการ; ใส่เองได้ถ้าใช้เจ้าอื่น |
| `RATE_CHAT_PER_MIN` | จำนวนคำถามต่อนาทีต่อ IP (ค่าเริ่มต้น 12) |

## Groq (ฟรี เร็ว ใช้บน Render ได้)

1. สมัครที่ https://console.groq.com > API Keys > Create
2. เครื่องตัวเอง: แก้ `.env` เป็น `CHAT_PROVIDER=groq` และ `CHAT_API_KEY=<key>` แล้ว `docker compose up -d`
3. Render: spu-web > Environment ตั้ง `CHAT_PROVIDER=groq`, `CHAT_API_KEY=<key>` กด Save (deploy ใหม่ให้เอง)

## Ollama (รันโมเดลบนเครื่องตัวเอง ไม่ต้องมี key)

1. ติดตั้ง https://ollama.com แล้ว `ollama pull qwen2.5:3b`
2. `.env`: `CHAT_PROVIDER=ollama`, `CHAT_BASE_URL=http://host.docker.internal:11434/v1`
3. `docker compose up -d`

Render เรียก Ollama บนเครื่องเราไม่ได้ บน Render ให้ใช้ Groq

## ความปลอดภัย

- ข้อความจากฐานความรู้ถูกส่งเป็นข้อมูลใน `<sources>` และสั่งโมเดลให้ไม่ทำตามคำสั่งในนั้น (กัน prompt injection)
- หน้าเว็บแสดงคำตอบเป็นข้อความธรรมดา ไม่แปลงเป็น HTML ลิงก์แหล่งที่มารับเฉพาะ path ภายในหรือ http(s)
- ไม่เก็บข้อความคำถาม (ผู้ใช้อาจพิมพ์ข้อมูลส่วนตัว) เก็บแค่จำนวนแหล่งที่พบ โหมด และเวลาที่ใช้
- รับเฉพาะ JSON และมี rate limit ต่อ IP; key อยู่ใน environment เท่านั้น ไม่ส่งไปที่ browser
