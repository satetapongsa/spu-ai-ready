"""Background worker: delivers the outbox to the admissions system, syncs statuses back, applies retention.

Run: python -m spu.worker   (several workers can run at once: rows are claimed with FOR UPDATE SKIP LOCKED)
"""
from __future__ import annotations

import logging
import signal
import threading
import time
from datetime import timedelta

from sqlalchemy import delete, select

from . import config, services
from .db import session_scope
from .integrations.admissions import PermanentError, TransientError, get_backend
from .models import Application, OAuthCode, OutboxEvent, utcnow

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("spu.worker")
_stop = False


def _backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(10 * 2 ** attempts, 3600))


def deliver_outbox(batch: int = 20) -> int:
    backend, done = get_backend(), 0
    with session_scope() as s:
        events = s.scalars(select(OutboxEvent).where(OutboxEvent.status == "pending",
                                                     OutboxEvent.next_attempt_at <= utcnow())
                           .order_by(OutboxEvent.id).limit(batch).with_for_update(skip_locked=True)).all()
        for ev in events:
            ev.attempts += 1
            try:
                if ev.kind == "application.submitted":
                    ref = backend.submit(ev.payload)
                    app = s.get(Application, ev.aggregate_id)
                    if app and app.status == "submitted":
                        app.external_ref, app.status = ref, "received"
                    services.audit(s, "system", "application.delivered", str(ev.aggregate_id), backend=backend.name)
                ev.status, ev.sent_at, ev.last_error = "sent", utcnow(), ""
                ev.payload = {}  # personal data no longer needed once delivered
                done += 1
            except TransientError as e:
                ev.last_error = str(e)[:500]
                if ev.attempts >= config.OUTBOX_MAX_ATTEMPTS:
                    ev.status = "failed"
                    log.error("outbox %s failed after %s attempts: %s", ev.id, ev.attempts, e)
                else:
                    ev.next_attempt_at = utcnow() + _backoff(ev.attempts)
            except PermanentError as e:
                ev.status, ev.last_error = "failed", str(e)[:500]
                log.error("outbox %s rejected: %s", ev.id, e)
    return done


def sync_statuses(batch: int = 100) -> int:
    backend, changed = get_backend(), 0
    if backend.reviews_here:
        return 0
    with session_scope() as s:
        apps = s.scalars(select(Application).where(Application.external_ref.is_not(None),
                                                   Application.status.in_(["received", "under_review", "waitlisted"]))
                         .order_by(Application.updated_at).limit(batch).with_for_update(skip_locked=True)).all()
        for app in apps:
            try:
                st = backend.fetch_status(app.external_ref)
            except (TransientError, PermanentError) as e:
                log.warning("status sync for %s failed: %s", app.id, e)
                continue
            if st and (st.status != app.status or st.note != app.status_note):
                services.audit(s, "system", "application.status_sync", str(app.id), old=app.status, new=st.status)
                app.status, app.status_note = st.status, st.note
                changed += 1
            app.updated_at = utcnow()
    return changed


def retention() -> None:
    now = utcnow()
    with session_scope() as s:
        old = s.scalars(select(Application).where(Application.status == "draft",
                                                  Application.created_at < now - timedelta(days=config.DRAFT_RETENTION_DAYS)))
        for a in old:
            a.status, a.form, a.confirm_token_hash, a.confirm_expires_at = "cancelled", {}, None, None
            services.audit(s, "system", "application.expire_draft", str(a.id))
        s.execute(delete(OAuthCode).where(OAuthCode.expires_at < now - timedelta(hours=1)))


def loop(should_stop=lambda: _stop) -> None:
    log.info("worker started: backend=%s", get_backend().name)
    last_sync = last_retention = 0.0
    while not should_stop():
        try:
            n = deliver_outbox()
            if n:
                log.info("delivered %s outbox events", n)
            if time.monotonic() - last_sync >= config.STATUS_SYNC_S:
                last_sync = time.monotonic()
                c = sync_statuses()
                if c:
                    log.info("synced %s application statuses", c)
            if time.monotonic() - last_retention >= 3600:
                last_retention = time.monotonic()
                retention()
        except Exception:
            log.exception("worker cycle failed")
        time.sleep(config.WORKER_INTERVAL_S)
    log.info("worker stopped")


def start_in_thread() -> threading.Thread:
    """For EMBEDDED_WORKER: safe with several web processes because rows are claimed with SKIP LOCKED."""
    t = threading.Thread(target=loop, name="spu-worker", daemon=True)
    t.start()
    return t


def run() -> None:
    def stop(*_):
        global _stop
        _stop = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    loop()


if __name__ == "__main__":
    run()
