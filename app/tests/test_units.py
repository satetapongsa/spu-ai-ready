"""Unit tests that need no database: embedding, chunking, recommendation, AEO builders, security, URL guard."""
import socket
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from spu import aeo
from spu.embedding import cosine, embed, trigram_overlap
from spu.ingest import IngestError, check_url, html_to_text
from spu.knowledge import chunk_text
from spu.recommend import ProgramProfile, recommend
from spu.security import RateLimiter, password_problem, token_hash, verify_or_dummy, hash_password
from spu.services import RuleError, clean_form
from spu.web.common import safe_next


def test_embedding_is_normalised_and_similar_for_related_thai_text():
    a, b, c = embed("ค่าเล่าเรียนวิศวกรรมคอมพิวเตอร์"), embed("ค่าเทอมวิศวกรรมคอมพิวเตอร์"), embed("ทุนนักกีฬา")
    assert abs(cosine(a, a) - 1) < 1e-9
    assert cosine(a, b) > cosine(a, c)
    assert trigram_overlap("เขียนโปรแกรม", "เขียนโปรแกรม") == 1.0


def test_chunk_text_respects_size():
    text = "\n".join(["ย่อหน้า " + "ก" * 200] * 10)
    chunks = chunk_text(text, size=600)
    assert all(len(c) <= 600 for c in chunks) and len(chunks) >= 3


PROGS = [
    ProgramProfile(1, "computer-engineering", "วิศวกรรมคอมพิวเตอร์", "IT", ["เขียนโปรแกรม", "programming", "IoT"],
                   "ฮาร์ดแวร์และซอฟต์แวร์", "วิศวกรซอฟต์แวร์, Backend Developer"),
    ProgramProfile(2, "game-animation", "เกมและแอนิเมชัน", "DM", ["เกม", "game development", "วาดรูป"], "ออกแบบเกม",
                   "Game Designer"),
    ProgramProfile(3, "accounting", "การบัญชี", "ACC", ["คณิตศาสตร์", "การเงิน"], "บัญชี", "นักบัญชี"),
    ProgramProfile(4, "closed", "หลักสูตรปิด", "X", ["เกม"], "", "", is_open=False),
]


def test_recommend_ranks_matching_programs_and_explains():
    recs = recommend(PROGS, ["เกม"], ["เขียนโปรแกรม"], None, 5)
    slugs = [r.slug for r in recs]
    assert slugs[:2] == ["game-animation", "computer-engineering"] or slugs[:2] == ["computer-engineering", "game-animation"]
    assert "closed" not in slugs
    assert all(r.reasons for r in recs[:2])
    assert len(recs) <= 5


def test_recommend_uses_synonyms():
    recs = recommend(PROGS, [], ["coding"], None, 3)
    assert recs and recs[0].slug == "computer-engineering"


def test_robots_blocks_private_paths_and_training_by_default():
    txt = aeo.build_robots("https://x.test", allow_training=False)
    assert "User-agent: OAI-SearchBot" in txt and "Disallow: /admin/" in txt
    training = txt.split("# AI training crawlers")[1]
    assert "Disallow: /\n" in training
    assert txt.strip().endswith("Sitemap: https://x.test/sitemap.xml")


def test_sitemap_escapes_and_lists_urls():
    xml = aeo.build_sitemap("https://x.test", [("/a?b=1&c=2", datetime(2027, 1, 5, tzinfo=timezone.utc))])
    assert "&amp;" in xml and "<lastmod>2027-01-05</lastmod>" in xml


def test_jsonld_script_cannot_close_tag():
    s = aeo.jsonld_script({"name": "</script><script>alert(1)</script>"})
    assert "</script>" not in s


def test_program_jsonld_fields():
    p = SimpleNamespace(name_th="วิศวกรรมคอมพิวเตอร์", name_en="CE", summary="s", slug="ce", degree="วศ.บ.", years=4,
                        careers="a, b", tuition_per_term=42000, updated_at=None, faculty=SimpleNamespace(name_th="IT"))
    d = aeo.program_jsonld(p, "https://x.test")
    assert d["@type"] == "EducationalOccupationalProgram" and d["timeToComplete"] == "P4Y"
    assert d["offers"]["priceCurrency"] == "THB" and d["url"] == "https://x.test/programs/ce"


def test_passwords_and_tokens():
    assert password_problem("short")
    assert password_problem("ก" * 30)  # 90 bytes > 72
    h = hash_password("a-long-password")
    assert verify_or_dummy("a-long-password", h) and not verify_or_dummy("wrong-password", h)
    assert not verify_or_dummy("anything", None)
    assert len(token_hash("spu_x")) == 64


def test_rate_limiter_memory_fallback():
    rl = RateLimiter(None, "memory")  # the shared store would keep counts between runs
    assert all(rl.hit("k", 3, 60) for _ in range(3))
    assert not rl.hit("k", 3, 60)


def test_clean_form_validates_gpa_and_drops_unknown_fields():
    assert clean_form({"gpa": "3.5", "evil": "x"}) == {"gpa": "3.50"}
    with pytest.raises(RuleError):
        clean_form({"gpa": "5"})


def test_safe_next_blocks_open_redirect():
    assert safe_next("//evil.test") == "/me" and safe_next("https://evil.test") == "/me"
    assert safe_next("/admin") == "/admin"


def _resolver(ip):
    return lambda host, port, proto=0: [(socket.AF_INET, socket.SOCK_STREAM, proto, "", (ip, port))]


def test_check_url_ssrf_guard():
    ok = check_url("https://www.spu.ac.th/x", {"www.spu.ac.th"}, _resolver("8.8.8.9"))
    assert ok.startswith("https://")
    for bad in ["http://www.spu.ac.th/", "https://evil.test/", "https://user@www.spu.ac.th/", "https://www.spu.ac.th:8443/"]:
        with pytest.raises(IngestError):
            check_url(bad, {"www.spu.ac.th"}, _resolver("8.8.8.8"))
    with pytest.raises(IngestError):
        check_url("https://www.spu.ac.th/", {"www.spu.ac.th"}, _resolver("169.254.169.254"))


def test_html_to_text_strips_scripts():
    title, text = html_to_text("<title>T</title><script>bad()</script><p>หนึ่ง</p><p>สอง</p>")
    assert title == "T" and "bad" not in text and "หนึ่ง" in text and "สอง" in text


def test_recommend_weights_interests_and_avoids_partial_word_matches():
    progs = PROGS + [
        ProgramProfile(5, "robotics", "วิศวกรรมหุ่นยนต์", "ENG", ["หุ่นยนต์", "คณิตศาสตร์", "ประดิษฐ์"], "ระบบอัตโนมัติ", "วิศวกร"),
        ProgramProfile(6, "data-ai", "วิทยาการข้อมูลและปัญญาประดิษฐ์", "IT", ["ปัญญาประดิษฐ์", "คณิตศาสตร์", "ai"],
                       "machine learning", "AI Engineer"),
    ]
    recs = recommend(progs, ["เกม", "AI"], ["เขียนโปรแกรม", "คณิตศาสตร์"], None, 5)
    assert recs[0].slug == "data-ai"
    assert {r.slug for r in recommend(progs, ["เกม", "AI"], ["เขียนโปรแกรม"], None, 2)} == {"data-ai", "game-animation"}
    robot = next(r for r in recs if r.slug == "robotics")
    assert not any('"AI"' in w for w in robot.reasons)


def test_seo_result_escapes_and_marks_private_pages_noindex():
    from spu import seo
    r = seo._result("/x", 'a"<b>', "d " * 200, "<p>x</p>", [{"name": "</script><script>"}])
    assert r["title"].endswith("| SPU AI Ready") and len(r["description"]) <= seo.DESC_CHARS
    assert "</script>" not in r["jsonld"][0] and r["canonical"].endswith("/x")
    assert seo.page_seo(None, "/me")["robots"].startswith("noindex")
    assert seo.page_seo(None, "/applications/confirm/abc")["robots"].startswith("noindex")
    assert seo.not_found("/nope")["status"] == 404
    # links the AI tools hand out must not answer 404 at the edge
    assert seo.page_seo(None, "/apply")["status"] == 200
    assert seo.page_seo(None, "/skills")["status"] == 301


def test_seo_moved_pages_answer_301_to_the_new_address(monkeypatch):
    from spu import config, seo
    monkeypatch.setattr(seo, "_page_seo", lambda s, path: seo.not_found(path))
    r = seo.page_seo(None, "/programs/cyber-security/")
    assert r["status"] == 301 and r["location"] == config.SITE_URL + "/programs/information-technology"
    assert seo.page_seo(None, "/programs/never-existed")["status"] == 404
    assert all(to.startswith("/") and not to.startswith("//") for to in seo.MOVED.values())


def test_program_faq_answers_from_program_data():
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS
    from spu import seo
    fac = NS(name_th="คณะเทคโนโลยีสารสนเทศ")
    p = NS(name_th="วิทยาการคอมพิวเตอร์", years=4, degree="วท.บ.", faculty=fac, careers="โปรแกรมเมอร์", tuition_per_term=45100)
    rnd = NS(name="รอบ 1 Portfolio", open_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
             close_at=datetime(2027, 1, 15, tzinfo=timezone.utc))
    faq = dict(seo.program_faq(p, rnd))
    assert "45,100 บาท" in faq["ค่าเทอมวิทยาการคอมพิวเตอร์ ม.ศรีปทุม เท่าไร"]
    assert faq["จบวิทยาการคอมพิวเตอร์ ทำงานอะไรได้บ้าง"] == "โปรแกรมเมอร์"
    assert "15 ม.ค. 2570" in faq["สมัครเรียนวิทยาการคอมพิวเตอร์ ได้เมื่อไร"]
    p.tuition_per_term, p.careers = 0, ""
    faq = seo.program_faq(p, None)
    assert len(faq) == 5 and "สอบถามมหาวิทยาลัย" in faq[0][1] and "2.75" in faq[3][1]
    ld = seo._faq_jsonld(faq)
    assert ld["@type"] == "FAQPage" and len(ld["mainEntity"]) == 5


def test_seo_verification_codes_are_validated(monkeypatch):
    from spu import config, seo
    monkeypatch.setattr(config, "GOOGLE_SITE_VERIFICATION", "abcDEF123_-xyz")
    monkeypatch.setattr(config, "BING_SITE_VERIFICATION", '"><script>')
    assert seo.verification() == {"google-site-verification": "abcDEF123_-xyz"}
    assert seo.page_seo(None, "/me")["verification"] == {}


def test_old_server_pages_redirect_only_public_pages():
    from spu.web.main import _public_page
    assert all(_public_page(p) for p in ["/", "/programs", "/programs/x", "/pages/fees", "/chat", "/connect"])
    assert not any(_public_page(p) for p in ["/login", "/me", "/admin", "/staff/applications", "/oauth/authorize",
                                             "/api/v1/home", "/llms.txt", "/robots.txt"])
