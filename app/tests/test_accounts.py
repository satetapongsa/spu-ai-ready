from datetime import datetime, timezone

from spu import accounts, config, mailer
from spu.models import User


def test_mail_headers_have_no_line_breaks():
    msg = mailer.build("a@example.com\r\nBcc: x@evil.test", "สวัสดี\nBcc: y@evil.test", "intro", "ปุ่ม",
                       "https://site.test/verify-email#t=abc", "outro")
    assert "\n" not in msg["To"] and "\n" not in msg["Subject"]
    assert msg["Bcc"] is None


def test_mail_link_is_escaped_in_html():
    msg = mailer.build("a@example.com", "s", "<b>hi</b>", "go", 'https://site.test/x#t=a"onmouseover="1', "o")
    html = msg.get_body(("html",)).get_content()
    assert "<b>hi</b>" not in html and "&lt;b&gt;" in html
    assert 'a"onmouseover' not in html


def test_mask_hides_most_of_the_address():
    assert mailer.mask("somchai@example.com") == "s***@example.com"


def test_send_without_smtp_reports_false(monkeypatch):
    monkeypatch.setattr(config, "SMTP_HOST", "")
    assert mailer.send(mailer.build("a@example.com", "s", "i", "b", "https://x.test/#t=1", "o")) is False


def test_session_stamp_follows_password_change():
    u = User(email="a@example.com", full_name="A", password_hash="x")
    assert accounts.session_stamp(u) == 0
    u.password_changed_at = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    assert accounts.session_stamp(u) == int(u.password_changed_at.timestamp())


def test_roles():
    assert "executive" in config.ROLES and "executive" in config.EXEC_ROLES
    assert "executive" not in config.STAFF_ROLES  # executives never see applicant lists
    assert set(config.STAFF_ROLES) <= set(config.STAFF_ENDPOINT_ROLES)
