"""AI readability without MCP, the MCP path, the fallback between them, and the shared source data.

No database: pages are built from plain model objects through a small stand-in session, then read back the way an AI
without MCP reads them (plain HTML, no JavaScript) and compared with the same data the MCP tools return.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from spu import aeo, answers, provenance, retrieval, seo, services
from spu.models import AdmissionRound, AeoFile, Faculty, Program, ProgramSkill

NOW = datetime.now(timezone.utc)


def _data(synced_hours_ago: float | None = 2):
    f = Faculty(id=1, slug="informatics", name_th="คณะเทคโนโลยีสารสนเทศ", name_en="Information Technology",
                summary="เรียนคอมพิวเตอร์และซอฟต์แวร์", updated_at=NOW - timedelta(days=3))
    cs = Program(id=7, slug="computer-science", name_th="วิทยาการคอมพิวเตอร์", name_en="Computer Science",
                 degree="วิทยาศาสตรบัณฑิต", years=4, tuition_per_term=Decimal("45600"), summary="เขียนโปรแกรมและ AI",
                 careers="Software Developer, AI Engineer", is_open=True, updated_at=NOW - timedelta(days=3),
                 skills=[ProgramSkill(skill="เขียนโปรแกรม")])
    it = Program(id=8, slug="information-technology", name_th="เทคโนโลยีสารสนเทศ", name_en="Information Technology",
                 degree="วิทยาศาสตรบัณฑิต", years=4, tuition_per_term=Decimal("43000"), summary="ระบบและเครือข่าย",
                 careers="", is_open=True, updated_at=NOW - timedelta(days=3), skills=[])
    closed = Program(id=9, slug="old-program", name_th="หลักสูตรที่ปิดแล้ว", name_en="Old", degree="x", years=4,
                     tuition_per_term=Decimal("1"), summary="", careers="", is_open=False, updated_at=NOW, skills=[])
    for p in (cs, it, closed):
        p.faculty = f
    f.programs = [cs, it, closed]
    open_round = AdmissionRound(id=1, year=2027, name="รอบ 1 Portfolio", open_at=NOW - timedelta(days=5),
                                close_at=NOW + timedelta(days=30), requirements="ม.6 หรือเทียบเท่า",
                                updated_at=NOW - timedelta(days=5))
    old_round = AdmissionRound(id=2, year=2026, name="รอบ 0", open_at=NOW - timedelta(days=90),
                               close_at=NOW - timedelta(days=60), requirements="", updated_at=NOW - timedelta(days=60))
    store = {Program: [cs, it], Faculty: [f], AdmissionRound: [old_round, open_round]}
    if synced_hours_ago is not None:
        when = (NOW - timedelta(hours=synced_hours_ago)).isoformat()
        store[(AeoFile, provenance.SYNC_STATE)] = AeoFile(name=provenance.SYNC_STATE, content=json.dumps({"synced_at": when}),
                                                           content_type="application/json")
    return store, f, cs, open_round, old_round


class FakeSession:
    """Answers the few queries the page builders make, from plain objects."""

    def __init__(self, store):
        self.store = store

    def _rows(self, stmt):
        return self.store.get(stmt.column_descriptions[0]["entity"], [])

    def scalar(self, stmt):
        rows = self._rows(stmt)
        return rows[0] if rows else None

    def scalars(self, stmt):
        return iter(self._rows(stmt))

    def get(self, model, key):
        return self.store.get((model, key))


def _as_served(r: dict) -> str:
    """The HTML the edge sends: tags in <head>, pre-rendered content in #root, the app script last."""
    return (f"<!doctype html><html lang=\"th\"><head><title>{r['title']}</title>"
            f"<link rel=\"canonical\" href=\"{r['canonical']}\">"
            + "".join(f'<script type="application/ld+json">{j}</script>' for j in r["jsonld"]) + "</head>"
            f"<body><div id=\"root\"><div class=\"wrap prerender\">{r['body_html']}</div></div>"
            "<script type=\"module\" src=\"/assets/app.js\"></script></body></html>")


# --- shared source data (provenance) --------------------------------------------------------
def test_status_is_sample_until_synced_then_pending_and_stale_when_old():
    assert provenance.state(None)["data_status"] == "sample"
    fresh = provenance.state(NOW - timedelta(hours=1), NOW)
    assert fresh["data_status"] == "pending_verification" and fresh["fresh"] and fresh["academic_year"] == "2570"
    old = provenance.state(NOW - timedelta(hours=provenance.FRESH_HOURS + 1), NOW)
    assert old["fresh"] is False and "ข้อมูลเก่า" in provenance.note(old)
    assert provenance.note(provenance.state(None)) == provenance.config.SAMPLE_DATA_NOTE


def test_closed_round_is_marked_expired_and_never_open():
    _store, _f, _cs, open_round, old_round = _data()
    st = provenance.state(NOW - timedelta(hours=1))
    assert provenance.for_round(old_round, st)["data_status"] == "expired"
    assert provenance.for_round(open_round, st)["data_status"] == "pending_verification"
    assert services.round_dict(old_round)["state"] == "closed"


def test_program_provenance_names_the_page_and_the_official_sources():
    _store, _f, cs, *_ = _data()
    pv = provenance.for_program(cs, provenance.state(NOW))
    assert pv["entity_id"] == "computer-science" and pv["updated_at"].endswith("Z")
    assert pv["source_urls"][0].endswith("/programs/computer-science")
    assert provenance.OFFICIAL_PAGES["tuition"] in pv["source_urls"]


# --- no-MCP path: plain HTML, no JavaScript ----------------------------------------------
def test_program_page_is_readable_without_javascript_and_matches_the_data():
    store, _f, cs, open_round, _old = _data()
    r = seo.page_seo(FakeSession(store), "/programs/computer-science")
    assert r["status"] == 200 and r["robots"].startswith("index")
    page = retrieval.read_page(_as_served(r))
    facts = retrieval.program_facts_from_page(page)
    assert facts["name_th"] == cs.name_th and facts["years"] == 4 and facts["tuition_per_term_thb"] == 45600
    assert facts["academic_year"] == "2570"
    assert "สรุป:" in page["text"] and "ม.6 หรือเทียบเท่า" in page["text"]  # direct answer and requirements
    assert provenance.OFFICIAL_PAGES["tuition"] in retrieval.official_links(page)
    assert "/apply?program=7" in r["body_html"] and "<main>" in r["body_html"] and "<time datetime=" in r["body_html"]
    types = {j["@type"] for j in page["jsonld"]}
    assert {"EducationalOccupationalProgram", "FAQPage", "BreadcrumbList"} <= types


def test_program_page_title_uses_the_official_term_fees_not_the_average():
    from spu.models import KbDocument
    store, *_ = _data()
    assert "ค่าเทอมเฉลี่ย 45,600" in seo.page_seo(FakeSession(store), "/programs/computer-science")["title"]
    store[KbDocument] = [KbDocument(url="/pages/fees", title="ค่าเทอม",
                                    content="วิทยาการคอมพิวเตอร์: เทอม 1 40,700 บาท, เทอม 2 37,800 บาท, ตลอดหลักสูตรประมาณ 373,600 บาท")]
    r = seo.page_seo(FakeSession(store), "/programs/computer-science")
    assert "ค่าเทอม 1 40,700 บาท" in r["title"] and "45,600" not in r["title"]
    assert "37,800 บาท" in r["body_html"] and "373,600 บาท" in r["body_html"]


def test_home_page_puts_key_facts_and_full_fees_before_the_long_lists():
    from spu.models import KbDocument
    store, *_ = _data()
    store[KbDocument] = [
        KbDocument(url="/pages/fees", title="ค่าเทอม", is_public=True,
                   content="วิทยาการคอมพิวเตอร์: เทอม 1 40,700 บาท, เทอม 2 37,800 บาท, ตลอดหลักสูตรประมาณ 373,600 บาท"),
        KbDocument(url="/pages/contact", title="ติดต่อ", is_public=True, content="- โทรฝ่ายรับสมัคร 02-558-6888\n\nแผนที่"),
        KbDocument(url="/pages/student-loan", title="กยศ.", is_public=True,
                   content="- กยศ. วงเงินกู้สูงสุด 70,000 บาท/ปี\n\nตาราง")]
    body = seo.page_seo(FakeSession(store), "/")["body_html"]
    facts, programs = body.find("ข้อมูลสำคัญปีการศึกษา"), body.find("หลักสูตรที่เปิดรับ")
    assert -1 < facts < programs
    head = body[:programs]
    assert "2 สาขา 1 คณะ" in head and "02-558-6888" in head and "70,000 บาท/ปี" in head
    assert 'href="/sitemap.xml"' in head and 'href="/pages/fees"' in head and "รอบ 1 Portfolio" in head
    assert "40,700 / 37,800 / 373,600" in body  # whole, not cut with "…"


def test_page_says_sample_when_never_synced():
    store, *_ = _data(synced_hours_ago=None)
    r = seo.page_seo(FakeSession(store), "/programs/computer-science")
    assert "ข้อมูลตัวอย่าง" in r["body_html"]


def test_admissions_page_shows_closed_rounds_as_closed():
    store, *_ = _data()
    body = seo.page_seo(FakeSession(store), "/admissions")["body_html"]
    assert "ปิดรับแล้ว" in body and "เปิดรับอยู่" in body and "<table>" in body


def test_faculty_page_has_a_comparison_table_without_closed_programs():
    store, *_ = _data()
    body = seo.page_seo(FakeSession(store), "/faculties/informatics")["body_html"]
    assert "เปรียบเทียบหลักสูตร" in body and "45,600" in body and "43,000" in body
    assert "หลักสูตรที่ปิดแล้ว" not in body


def test_unknown_page_is_404_and_old_recommend_page_moves_to_the_quiz():
    store, *_ = _data()
    s = FakeSession({**store, Program: []})
    assert seo.page_seo(s, "/programs/no-such-program")["status"] == 404
    moved = seo.page_seo(s, "/recommend")
    assert moved["status"] == 301 and moved["location"].endswith("/quiz")


# --- FAQ built from the data -------------------------------------------------------------
def test_faq_answers_come_from_the_data_with_sources():
    _store, f, _cs, open_round, old_round = _data()
    faq = answers.build_faq([f], [old_round, open_round], {"/pages/fees", "/pages/scholarships"})
    text = dict(faq)
    faculties_q = next(q for q in text if "มีคณะอะไรบ้าง" in q)
    assert "1 คณะ 2 หลักสูตร" in text[faculties_q] and provenance.OFFICIAL_PAGES["programs"] in text[faculties_q]
    tuition = next(a for q, a in faq if q.startswith("ค่าเทอม"))
    assert "43,000–45,600 บาท" in tuition and "/pages/fees" in tuition
    assert any("scholarships" in a for _q, a in faq)
    assert any(q.startswith("What faculties") for q, _a in faq)  # English questions too
    assert all("หลักสูตรที่ปิดแล้ว" not in a for _q, a in faq)
    assert answers.parse_faq(answers.faq_text(faq)) == faq


def test_faq_leaves_out_what_has_no_data():
    _store, f, *_ = _data()
    faq = answers.build_faq([f], [], set())
    assert not any("ทุน" in q for q, _a in faq) and not any("รอบ" in q for q, _a in faq)
    assert answers.build_faq([], [], set()) == []


def test_faq_page_is_questions_with_faqpage_schema():
    _store, f, _cs, open_round, _old = _data()
    content = answers.faq_text(answers.build_faq([f], [open_round], set()))
    body = seo._page_body(content, answers.parse_faq(content))
    assert body.count("<section><h2>") >= 5 and '<a href="' in body


def test_fee_lines_become_a_table():
    body = seo._page_body("ค่าเทอมแบบชำระเต็มจำนวน\nวิทยาการคอมพิวเตอร์: เทอม 1 36,400 บาท, เทอม 2 28,000 บาท", [])
    assert "<table>" in body and "36,400" in body and "<script" not in body


def test_fee_lines_with_regular_price_and_summer_are_table_rows_too():
    lines = [f"หลักสูตรที่มีชื่อค่อนข้างยาวสำหรับทดสอบ {i}: เทอม 1 40,600 บาท, เทอม 2 37,600 บาท, ตลอดหลักสูตรประมาณ 362,000 บาท "
             "(ราคาปกติ เทอม 1 45,600 บาท, เทอม 2 42,600 บาท) Summer 14,500 บาท" for i in range(47)]
    body = seo._page_body("\n".join(lines), [])
    assert body.count("<tr>") == 48 and "<p>" not in body
    assert "<td>45,600 / 42,600</td><td>14,500</td>" in body
    assert len(re.sub(r"<[^>]+>", " ", body)) < seo.READ_CHARS + 1500  # every program near the top, not cut halfway


def test_long_page_shows_short_answers_before_the_long_list():
    text = "\n".join(["- วงเงินสูงสุด 70,000 บาท/ปี", *["สาขาหนึ่ง 50,000"] * 500, "กู้ได้ที่ไหน?", "ยื่นผ่านระบบ DSL",
                      "สาขาไหนได้บ้าง?", "ก" * 900, "ที่มา: https://www.spu.ac.th/studentloan/"])
    body = seo._page_body(text, [])
    assert body.find("70,000") < body.find("ยื่นผ่านระบบ DSL") < body.find("สาขาหนึ่ง") < body.find("สาขาไหนได้บ้าง")
    assert body.count("ยื่นผ่านระบบ DSL") == 1 and body.count("สาขาหนึ่ง") == 500


# --- AI discovery files ---------------------------------------------------------------------
def test_ai_index_lists_open_entities_with_urls_and_dates():
    _store, f, _cs, open_round, _old = _data()
    data = json.loads(aeo.build_ai_index("https://example.test", [f], [open_round], [], provenance.state(NOW)))
    ids = {(e["type"], e["id"]) for e in data["entities"]}
    assert ("program", "computer-science") in ids and ("program", "old-program") not in ids
    assert all(e["url"].startswith("https://example.test/") and e["updated_at"] for e in data["entities"])
    assert data["academic_year"] == "2570" and data["datasets"]["sitemap"].endswith("/sitemap.xml")


def test_llms_full_states_the_source_policy():
    _store, f, _cs, _open, _old = _data()
    text = "\n".join(aeo.build_llms_guide("https://example.test", [f], []))
    assert "แหล่งที่มาและนโยบายข้อมูล" in text and "/ai-index.json" in text and provenance.OFFICIAL_PAGES["tuition"] in text


def test_sitemap_has_no_redirecting_or_private_urls():
    assert "/recommend" in seo.MOVED
    for p in aeo.PRIVATE_PATHS:
        assert seo.page_seo(FakeSession({}), p.rstrip("/") or "/")["robots"].startswith("noindex") or p == "/internal/"


# --- MCP path, fallback and agreement between the two ---------------------------------------
def _mcp_answer(cs, st):
    return {"program": {**services.program_dict(cs)}, "provenance": provenance.for_program(cs, st),
            "note": provenance.note(st)}


def _web(store):
    return lambda url: _as_served(seo.page_seo(FakeSession(store), url.split("example.test", 1)[-1]
                                               if "example.test" in url else "/" + url.split("/", 3)[-1]))


def test_mcp_answer_is_used_when_valid_and_agrees_with_the_page():
    store, _f, cs, *_ = _data()
    st = provenance.current(FakeSession(store))
    r = retrieval.Retriever(mcp=lambda tool, args: _mcp_answer(cs, st), fetch=_web(store)).program("computer-science")
    assert r.via == "mcp" and r.facts["academic_year"] == "2570" and r.sources
    web = retrieval.Retriever(mcp=None, fetch=_web(store)).program("computer-science")
    assert web.via == "web" and retrieval.same_facts(r.facts, web.facts) == []


@pytest.mark.parametrize("failure", ["timeout", "connection", "empty", "stale", "sample", "invalid"])
def test_falls_back_to_the_website_when_mcp_cannot_answer(failure):
    store, _f, cs, *_ = _data()
    calls = []

    def mcp(tool, args):
        calls.append(tool)
        if failure == "timeout":
            raise TimeoutError()
        if failure == "connection":
            raise ConnectionError()
        if failure == "empty":
            return {}
        if failure == "invalid":
            return {"program": {"name_th": ""}, "provenance": {"fresh": True}}
        st = provenance.state(None if failure == "sample" else NOW - timedelta(days=30))
        return _mcp_answer(cs, st)

    r = retrieval.Retriever(mcp=mcp, fetch=_web(store), retries=1).program("computer-science")
    assert r.via == "web" and r.facts["name_th"] == cs.name_th and r.warnings
    assert len(calls) == (2 if failure in ("timeout", "connection") else 1)  # one retry, never more


def test_retriever_refuses_odd_slugs_and_other_hosts():
    with pytest.raises(ValueError):
        retrieval.Retriever(mcp=None).program("../admin")
    with pytest.raises(retrieval.RetrievalError):
        retrieval.fetch_site_page("http://169.254.169.254/latest/meta-data")


def test_staff_only_documents_can_never_be_published():
    from spu import knowledge
    assert knowledge.is_private_url("/internal/admission-quota-plan") and not knowledge.is_private_url("/pages/faq")

    class Doc:
        def __init__(self, url):
            self.url, self.is_public = url, True

    docs = [Doc("/internal/x"), Doc("/pages/faq")]

    class S:
        def scalars(self, _q):
            return docs

    assert knowledge.hide_private_documents(S()) == 1
    assert [d.is_public for d in docs] == [False, True]


def test_home_page_says_what_the_site_is_and_how_ai_reaches_it():
    from spu import config, provenance
    html = seo._home_about("มหาวิทยาลัยศรีปทุม")
    questions = [q for q, _, _ in html]
    assert questions == ["SPU AI Ready คืออะไร", "ต้องเข้าสู่ระบบไหม", "ใช้กับ ChatGPT, Claude หรือ Gemini ได้อย่างไร"]
    what, login, ai = (plain for _, _, plain in html)
    assert provenance.OFFICIAL_SITE in what and "ยังไม่ใช่เว็บไซต์ทางการ" in what
    assert "ไม่ต้องเข้าสู่ระบบ" in login
    assert config.MCP_PUBLIC_URL in ai and "/llms.txt" in ai and "/connect" in ai
    assert "/quiz" in ai
    prompt = seo._paste_prompt()
    assert all(config.SITE_URL + p in prompt for p in ("/llms.txt", "/pages/fees", "/pages/scholarships", "/quiz"))
    assert '<a href="/connect">' in html[2][1] and '<a href="/llms.txt">' in html[2][1]


def test_robots_txt_does_not_point_at_internal_or_exec_pages():
    assert "/internal/" not in aeo.PRIVATE_PATHS and "/exec" not in aeo.PRIVATE_PATHS
    assert "/admin/" in aeo.PRIVATE_PATHS and "/applications/" in aeo.PRIVATE_PATHS
