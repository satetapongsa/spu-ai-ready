"""GEO: who reads the site, and how AI answers about the university are scored. No database."""
from spu import geo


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
