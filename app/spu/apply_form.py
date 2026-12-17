"""The application form, laid out like the university's own admission form (sections 1-7).

One definition drives everything: the web form (React), the form inside a chat (MCP Apps), the server checks
and the staff view. A draft may be incomplete; submitting needs every required field (missing()).

Field keys: key, label, type (text|tel|email|date|number|select|radio|check), req, max, opts, w (columns of 4),
hint, ph (placeholder), pattern (also checked here), show_if {key: value}, chat=False (not asked in a chat).
The national ID is optional and never asked in a chat: chat messages pass through the AI provider.
"""
from __future__ import annotations

import re
from datetime import date

PROVINCES = [
    "กรุงเทพมหานคร", "กระบี่", "กาญจนบุรี", "กาฬสินธุ์", "กำแพงเพชร", "ขอนแก่น", "จันทบุรี", "ฉะเชิงเทรา", "ชลบุรี",
    "ชัยนาท", "ชัยภูมิ", "ชุมพร", "เชียงราย", "เชียงใหม่", "ตรัง", "ตราด", "ตาก", "นครนายก", "นครปฐม", "นครพนม",
    "นครราชสีมา", "นครศรีธรรมราช", "นครสวรรค์", "นนทบุรี", "นราธิวาส", "น่าน", "บึงกาฬ", "บุรีรัมย์", "ปทุมธานี",
    "ประจวบคีรีขันธ์", "ปราจีนบุรี", "ปัตตานี", "พระนครศรีอยุธยา", "พะเยา", "พังงา", "พัทลุง", "พิจิตร", "พิษณุโลก",
    "เพชรบุรี", "เพชรบูรณ์", "แพร่", "ภูเก็ต", "มหาสารคาม", "มุกดาหาร", "แม่ฮ่องสอน", "ยะลา", "ยโสธร", "ร้อยเอ็ด",
    "ระนอง", "ระยอง", "ราชบุรี", "ลพบุรี", "ลำปาง", "ลำพูน", "เลย", "ศรีสะเกษ", "สกลนคร", "สงขลา", "สตูล",
    "สมุทรปราการ", "สมุทรสงคราม", "สมุทรสาคร", "สระแก้ว", "สระบุรี", "สิงห์บุรี", "สุโขทัย", "สุพรรณบุรี", "สุราษฎร์ธานี",
    "สุรินทร์", "หนองคาย", "หนองบัวลำภู", "อ่างทอง", "อำนาจเจริญ", "อุดรธานี", "อุตรดิตถ์", "อุทัยธานี", "อุบลราชธานี",
]
YEARS = [str(y) for y in range(2571, 2559, -1)]  # Buddhist years, newest first
# The scholarship types on the official scholarships page for academic year 2570 (spu.ac.th/scholarships/).
SCHOLARSHIPS = ["ไม่ประสงค์รับทุน", "ทุน SPU ตัวจริง", "ทุน Influencer", "ทุนคณะ", "ทุน SPU Portfolio", "ทุน SPU โควตา",
                "ทุนความสามารถพิเศษ (กีฬา ดนตรี การแสดง)", "ทุนเรียนดี"]
TRANSFER_KINDS = ["เทียบโอนรายบุคคล (จบ ปวส./อนุปริญญา)", "เทียบโอนปริญญาตรีใบที่ 2", "เทียบโอนจากสถาบันอื่น",
                  "ลาออกแล้วเข้าใหม่"]

NAME_TH = r"^[฀-๿ .'-]+$"
NAME_EN = r"^[A-Za-z][A-Za-z .'-]*$"
PHONE = r"^0[0-9]{8,9}$"

SECTIONS: list[dict] = [
    {"id": "person", "title": "1. ข้อมูลผู้สมัคร", "fields": [
        {"key": "national_id", "label": "เลขที่บัตรประชาชน", "type": "text", "max": 20, "w": 2, "chat": False,
         "hint": "หรือเลขหนังสือเดินทาง ไม่บังคับ แสดงบัตรตัวจริงตอนยืนยันเอกสารได้", "ph": "13 หลัก"},
        {"key": "birth_date", "label": "วันเดือนปีเกิด", "type": "date", "req": True, "w": 2},
        {"key": "prefix", "label": "คำนำหน้าชื่อ", "type": "select", "req": True, "opts": ["นาย", "นางสาว", "นาง", "ไม่ระบุ"]},
        {"key": "gender", "label": "เพศ", "type": "select", "opts": ["ชาย", "หญิง", "ไม่ระบุ"]},
        {"key": "nationality", "label": "สัญชาติ", "type": "select", "req": True, "opts": ["ไทย", "อื่น ๆ"], "w": 2},
        {"key": "first_name_th", "label": "ชื่อ (ภาษาไทย)", "type": "text", "req": True, "max": 80, "w": 2, "pattern": NAME_TH},
        {"key": "last_name_th", "label": "นามสกุล (ภาษาไทย)", "type": "text", "req": True, "max": 80, "w": 2, "pattern": NAME_TH},
        {"key": "first_name_en", "label": "ชื่อ (ภาษาอังกฤษ)", "type": "text", "req": True, "max": 80, "w": 2, "pattern": NAME_EN},
        {"key": "last_name_en", "label": "นามสกุล (ภาษาอังกฤษ)", "type": "text", "req": True, "max": 80, "w": 2, "pattern": NAME_EN},
        {"key": "phone", "label": "เบอร์มือถือ", "type": "tel", "req": True, "max": 12, "pattern": PHONE, "ph": "0812345678"},
        {"key": "line_id", "label": "Line ID", "type": "text", "max": 40},
        {"key": "parent_phone", "label": "เบอร์มือถือผู้ปกครอง", "type": "tel", "req": True, "max": 12, "pattern": PHONE, "w": 2},
    ]},
    {"id": "address", "title": "2. ที่อยู่ปัจจุบัน", "fields": [
        {"key": "house_no", "label": "บ้านเลขที่", "type": "text", "req": True, "max": 30},
        {"key": "moo", "label": "หมู่ที่", "type": "text", "max": 10},
        {"key": "road", "label": "ถนน / ซอย", "type": "text", "max": 100, "w": 2},
        {"key": "province", "label": "จังหวัด", "type": "select", "req": True, "opts": PROVINCES, "w": 2},
        {"key": "district", "label": "เขต / อำเภอ", "type": "text", "req": True, "max": 80},
        {"key": "subdistrict", "label": "แขวง / ตำบล", "type": "text", "req": True, "max": 80},
        {"key": "postal_code", "label": "รหัสไปรษณีย์", "type": "text", "req": True, "max": 5, "pattern": r"^[0-9]{5}$"},
    ]},
    {"id": "education", "title": "3. จบการศึกษา", "fields": [
        {"key": "education", "label": "วุฒิการศึกษา", "type": "select", "req": True, "w": 2,
         "opts": ["มัธยมศึกษาปีที่ 6", "ปวช.", "ปวส.", "กศน.", "อนุปริญญา", "ปริญญาตรี", "เทียบเท่า (ต่างประเทศ)"]},
        {"key": "school_province", "label": "จังหวัดโรงเรียน", "type": "select", "req": True, "opts": PROVINCES, "w": 2},
        {"key": "school", "label": "โรงเรียน / สถาบัน", "type": "text", "req": True, "max": 200, "w": 4},
        {"key": "year_start", "label": "ปีที่เข้าศึกษา (พ.ศ.)", "type": "select", "req": True, "opts": YEARS},
        {"key": "year_end", "label": "ปีที่จบ (พ.ศ.)", "type": "select", "req": True, "opts": YEARS},
        {"key": "gpa", "label": "เกรดเฉลี่ยสะสม", "type": "number", "req": True, "max": 4, "ph": "3.25"},
        {"key": "transfer", "label": "การเทียบโอน", "type": "radio", "req": True, "w": 4,
         "opts": ["ไม่ต้องการเทียบโอน", "ต้องการเทียบโอน"]},
        {"key": "transfer_kind", "label": "ประเภทการเทียบโอน", "type": "select", "req": True, "opts": TRANSFER_KINDS, "w": 4,
         "show_if": {"transfer": "ต้องการเทียบโอน"}},
    ]},
    {"id": "program", "title": "4. คณะ / สาขาที่สมัคร", "fields": []},  # program and round: chosen separately
    {"id": "loan", "title": "5. กองทุนเงินให้กู้ยืมเพื่อการศึกษา (กยศ.)", "fields": [
        {"key": "student_loan", "label": "ความประสงค์กู้ยืม (ภาคเรียนที่ 1)", "type": "radio", "req": True, "w": 4,
         "opts": ["ไม่ต้องการกู้ยืม", "ต้องการกู้ยืม"]},
    ]},
    {"id": "scholarship", "title": "6. ทุนการศึกษา", "fields": [
        {"key": "scholarship", "label": "ทุนการศึกษาที่เลือกรับ", "type": "select", "req": True, "opts": SCHOLARSHIPS, "w": 2},
        {"key": "scholarship_2", "label": "ทุนการศึกษาที่สนใจเพิ่มเติม", "type": "select", "opts": SCHOLARSHIPS[1:], "w": 2},
    ]},
    {"id": "insurance", "title": "7. ประกันอุบัติเหตุ", "fields": [
        {"key": "insurance_ack", "label": "รับทราบว่ามหาวิทยาลัยจัดทำประกันอุบัติเหตุให้นักศึกษาใหม่ ตามเงื่อนไขการถือกรมธรรม์ "
                                   "และแผนความคุ้มครองที่มหาวิทยาลัยทำไว้กับบริษัทประกันภัย",
         "type": "check", "req": True, "w": 4},
    ]},
]
FIELDS = {f["key"]: f for sec in SECTIONS for f in sec["fields"]}
DEFAULTS = {"nationality": "ไทย", "transfer": "ไม่ต้องการเทียบโอน", "student_loan": "ไม่ต้องการกู้ยืม",
            "scholarship": "ไม่ประสงค์รับทุน"}
# old drafts used these keys too; kept so nothing already saved is lost
LEGACY = {"note": 500}


class FormError(ValueError):
    pass


CHAT_NOTE = {"national_id": "ไม่ต้องกรอกในแชต แสดงบัตรตัวจริงหรือกรอกบนเว็บตอนยืนยันเอกสาร"}


def schema(chat: bool = False) -> dict:
    """The form for a renderer. chat=True shows a short note in place of what is never asked in a chat."""
    def shown(f: dict) -> dict:
        if chat and f.get("chat") is False:
            return {"key": f["key"], "label": f["label"], "type": "note", "w": f.get("w", 1), "text": CHAT_NOTE[f["key"]]}
        return f
    return {"sections": [{**sec, "fields": [shown(f) for f in sec["fields"]]} for sec in SECTIONS], "defaults": DEFAULTS}


def usable_prefill(form: dict) -> dict:
    """An earlier answer, minus choices that are no longer on the form (e.g. a renamed scholarship): those are asked again."""
    opts = {f["key"]: f["opts"] for sec in SECTIONS for f in sec["fields"] if f["type"] in ("select", "radio")}
    return {k: v for k, v in form.items() if k not in opts or v in opts[k]}


def _thai_id_ok(v: str) -> bool:
    total = sum(int(v[i]) * (13 - i) for i in range(12))
    return (11 - total % 11) % 10 == int(v[12])


def _check(f: dict, v: str) -> str:
    label = f["label"]
    if f["type"] in ("select", "radio") and v not in f["opts"]:
        raise FormError(f"{label}: เลือกจากรายการเท่านั้น")
    if f["type"] == "tel":
        v = re.sub(r"[\s-]", "", v)
    if f["type"] == "number":
        try:
            g = float(v)
        except ValueError:
            raise FormError(f"{label} ต้องเป็นตัวเลข 0.00-4.00")
        if not 0 <= g <= 4:
            raise FormError(f"{label} ต้องอยู่ระหว่าง 0.00-4.00")
        v = f"{g:.2f}"
    if f["type"] == "date":
        try:
            d = date.fromisoformat(v)
        except ValueError:
            raise FormError(f"{label} ไม่ถูกต้อง (ปี-เดือน-วัน)")
        age = (date.today() - d).days / 365.25
        if not 12 <= age <= 80:
            raise FormError(f"{label} ไม่ถูกต้อง")
        v = d.isoformat()
    if f["key"] == "national_id":
        v = re.sub(r"[\s-]", "", v).upper()
        if v.isdigit():
            if len(v) != 13 or not _thai_id_ok(v):
                raise FormError("เลขที่บัตรประชาชนไม่ถูกต้อง (13 หลัก)")
        elif not re.fullmatch(r"[A-Z0-9]{6,20}", v):
            raise FormError("เลขหนังสือเดินทางไม่ถูกต้อง")
    if f.get("pattern") and not re.fullmatch(f["pattern"], v):
        raise FormError(f"{label} รูปแบบไม่ถูกต้อง")
    return v


def clean(form: dict | None) -> dict:
    """Known fields only, trimmed, cut to length and checked. Empty values are dropped (a draft may be partial)."""
    out: dict = {}
    for k, raw in (form or {}).items():
        f = FIELDS.get(k)
        if f is None:
            if k in LEGACY and raw is not None and str(raw).strip():
                out[k] = str(raw).strip()[:LEGACY[k]]
            continue
        if f["type"] == "check":
            if raw is True or str(raw).lower() in ("true", "1", "on", "yes"):
                out[k] = True
            continue
        if raw is None or not str(raw).strip():
            continue
        out[k] = _check(f, str(raw).strip()[: f.get("max", 120)])
    return out


def _shown(f: dict, form: dict) -> bool:
    cond = f.get("show_if")
    return not cond or all(form.get(k) == v for k, v in cond.items())


def missing(form: dict) -> list[str]:
    """Labels of required fields that are still empty: the reason a draft cannot be sent yet."""
    return [f["label"] if f["type"] != "check" else "รับทราบเรื่องประกันอุบัติเหตุ"
            for sec in SECTIONS for f in sec["fields"]
            if f.get("req") and _shown(f, form) and not form.get(f["key"])]


def full_name(form: dict) -> str:
    return " ".join(x for x in (form.get("prefix") if form.get("prefix") != "ไม่ระบุ" else "",
                                form.get("first_name_th"), form.get("last_name_th")) if x).strip()


def labelled(form: dict, mask_id: bool = False) -> list[dict]:
    """The filled form by section, for staff and summaries. mask_id hides all but the last 4 digits."""
    out = []
    for sec in SECTIONS:
        rows = []
        for f in sec["fields"]:
            v = form.get(f["key"])
            if v in (None, "", False):
                continue
            if f["type"] == "check":
                v = "รับทราบแล้ว"
            elif f["key"] == "national_id" and mask_id:
                v = "•" * max(len(str(v)) - 4, 0) + str(v)[-4:]
            rows.append({"label": f["label"], "value": str(v)})
        if rows:
            out.append({"title": sec["title"], "rows": rows})
    return out
