"""GEO: who reads the site, and how AI answers about the university are scored. No database."""
import pytest

from spu import aeo_audit, config, geo


def test_crawlers_and_ai_referrals_are_told_apart():
    assert geo.classify("Mozilla/5.0; compatible; OAI-SearchBot/1.0", "") == ("ai_search", "OpenAI search")
    assert geo.classify("Mozilla/5.0 (compatible; GPTBot/1.2)", "") == ("ai_training", "OpenAI training")
    assert geo.classify("Mozilla/5.0 Claude-User/1.0", "")[0] == "ai_user"
    assert geo.classify("Mozilla/5.0 (compatible; Googlebot/2.1)", "") == ("search", "Googlebot")
    assert geo.classify("Mozilla/5.0 Chrome/131", "https://chatgpt.com/") == ("ai_referral", "ChatGPT")
    assert geo.classify("Mozilla/5.0 Chrome/131", "https://www.perplexity.ai/search?q=x") == ("ai_referral", "Perplexity")
    assert geo.classify("Mozilla/5.0 Chrome/131", "https://www.google.co.th/") == ("search_referral", "Google")
    assert geo.classify("Mozilla/5.0 Chrome/131", "https://site.test/programs", "site.test") is None
    assert geo.classify("Mozilla/5.0 Chrome/131", "") is None
    assert geo.classify("Mozilla/5.0", "https://evilchatgpt.com/") is None  # look-alike host is not ChatGPT


def test_only_clean_paths_are_stored():
    assert geo.clean_path("/programs/computer-science?utm=x") == "/programs/computer-science"
    assert geo.clean_path("/llms.txt") == "/llms.txt"
    assert geo.clean_path("javascript:alert(1)") is None
    assert geo.clean_path("/a b<script>") is None


def test_answer_score_counts_mention_citation_and_correct_figures():
    known = {45600, 36400, 28000}
    sc = geo.score_answer("วิทยาการคอมพิวเตอร์ ม.ศรีปทุม ค่าเทอมประมาณ 45,600 บาท ดู https://www.spu.ac.th/term/ "
                          "ส่วน ม.กรุงเทพ 60,000 บาท", known)
    assert sc.mentions_spu and sc.cites_official and sc.cited_urls == ["https://www.spu.ac.th/term/"]
    assert (sc.baht_checked, sc.baht_correct) == (2, 1) and sc.facts_ok is False
    assert "มหาวิทยาลัยกรุงเทพ" in sc.competitors
    none = geo.score_answer("ไม่ทราบข้อมูล", known)
    assert not none.mentions_spu and not none.cites_official and none.facts_ok is None


def test_report_says_no_data_instead_of_inventing_numbers():
    text = geo.report([], set(), None, {"measured": False})
    assert text.count("no data") >= 2 and "%" not in text


def test_report_rates_come_only_from_observations():
    obs = [{"provider": "ChatGPT", "mode": "no_mcp", "question_id": "q05",
            "answer": "ค่าเทอม ม.ศรีปทุม 45,600 บาท https://www.spu.ac.th/term/"},
           {"provider": "ChatGPT", "mode": "no_mcp", "question_id": "q13", "answer": "ลองดู ม.รังสิต"}]
    text = geo.report(obs, {45600}, [{"id": "q08", "question": "ทุน", "best_url": None, "score": 0.0, "gap": True}])
    assert "| ChatGPT | no_mcp | 2 | 1/2 (50%) | 1/2 (50%) | 1/1 (100%) | 1/2 (50%) |" in text
    assert "- q13" in text and "q08 ทุน" in text


def test_question_set_covers_the_required_questions_in_two_languages():
    ids = [q[0] for q in geo.QUESTIONS]
    assert len(ids) == len(set(ids)) and sum(q[1] == "th" for q in geo.QUESTIONS) >= 12
    assert any(q[1] == "en" for q in geo.QUESTIONS)


def test_a_link_to_our_site_is_counted_apart_from_the_official_one(monkeypatch):
    monkeypatch.setattr(config, "SITE_URL", "https://ours.example")
    ours = geo.score_answer("ดู https://ours.example/pages/fees", set())
    official = geo.score_answer("ดู https://www.spu.ac.th/term/", set())
    assert ours.cites_ours and ours.cites_official
    assert official.cites_official and not official.cites_ours


def test_fee_questions_only_accept_tuition_figures_others_accept_any_published_figure():
    tuition, published = {45600}, {45600, 40000}
    assert geo.known_for("q05", tuition, published) == tuition
    assert geo.known_for("q08", tuition, published) == published  # a scholarship amount is not a wrong fee


def test_summary_counts_each_app_and_mode_separately():
    row = dict(provider="ChatGPT", mode="no_mcp", mentions_spu=True, cites_official=False, cites_ours=False,
               baht_checked=2, baht_correct=1, competitors="มหาวิทยาลัยรังสิต")
    out = geo.summarize([row, {**row, "mentions_spu": False, "baht_checked": 0, "baht_correct": 0, "competitors": ""},
                         {**row, "mode": "mcp", "cites_official": True, "competitors": ""}])
    assert [(r["provider"], r["mode"], r["answers"]) for r in out] == [("ChatGPT", "mcp", 1), ("ChatGPT", "no_mcp", 2)]
    assert out[1] | {} == {"provider": "ChatGPT", "mode": "no_mcp", "answers": 2, "mentions_spu": 1,
                           "cites_official": 0, "cites_ours": 0, "baht_checked": 2, "baht_correct": 1, "competitors": 1}


def _page(**over):
    base = {"path": "/x", "status": 200, "robots": "index, follow", "title": "หัวข้อ | SPU",
            "description": "คำอธิบายหน้าที่ยาวพอให้คนและ AI รู้ว่าหน้านี้เกี่ยวกับอะไร และมีอะไรให้อ่าน",
            "jsonld": ["{}"], "body_html": "<main><nav><a href='/'>หน้าแรก</a></nav><h1>หัวข้อ</h1><p>" + "ก" * 300 + "</p></main>"}
    return base | over


def test_a_complete_page_has_nothing_to_fix():
    assert aeo_audit.check_page(_page()) == []


@pytest.mark.parametrize("over,expected", [
    ({"status": 404}, "404"), ({"robots": "noindex, nofollow"}, "ดัชนี"), ({"description": "สั้น"}, "คำอธิบาย"),
    ({"jsonld": []}, "JSON-LD"), ({"body_html": "<main><p>" + "ก" * 300 + "</p></main>"}, "h1"),
    ({"body_html": "<main><h1>x</h1><nav>" + "ก" * 500 + "</nav></main>"}, "เนื้อหาน้อย"),
    ({"body_html": "<main><h1>x</h1><p>" + "ก" * 7000 + "</p></main>"}, "6,000")])
def test_each_weakness_of_a_page_is_named(over, expected):
    assert any(expected in issue for issue in aeo_audit.check_page(_page(**over)))


def test_pages_sharing_a_title_or_description_are_flagged():
    rows = aeo_audit.check_pages([_page(path="/a"), _page(path="/b"), _page(path="/c", title="อื่น", description="ค" * 60)])
    assert [bool(r["issues"]) for r in sorted(rows, key=lambda r: r["path"])] == [True, True, False]
