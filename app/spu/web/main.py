"""Web app: public site + AEO files + applicant account + admin. Run: uvicorn spu.web.main:app"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.sessions import SessionMiddleware

from .. import config
from . import account, admin, admin_api, api_v1, gateway, oauth_routes, public, staff
from .common import BASE, CSP, templates

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("spu")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    if config.EMBEDDED_WORKER:
        from .. import worker

        worker.start_in_thread()
    if config.SPU_SYNC_HOURS > 0:
        from .. import spu_sync

        spu_sync.start_in_thread(config.SPU_SYNC_HOURS)
    yield


app = FastAPI(title="SPU AI Ready Platform", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY, session_cookie="spu_session",
                   max_age=8 * 3600, same_site="lax", https_only=config.COOKIE_SECURE)


SEPARATE_SITE = config.SITE_URL != config.PUBLIC_BASE_URL
# public pages that the React app on SITE_URL serves; the old server versions here only send people there
PUBLIC_PAGES = ("/", "/programs", "/admissions", "/search", "/recommend", "/connect", "/chat", "/quiz")


def _public_page(path: str) -> bool:
    return path in PUBLIC_PAGES or path.startswith(("/programs/", "/pages/"))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    if SEPARATE_SITE and request.method == "GET" and _public_page(request.url.path):
        query = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(config.SITE_URL + request.url.path + query, status_code=301)
    resp = await call_next(request)
    resp.headers.setdefault("Content-Security-Policy", CSP)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    # the edge worker swaps this address for the domain the visitor used, so any domain on the worker works
    resp.headers["X-SPU-Site-Url"] = config.SITE_URL
    if config.COOKIE_SECURE:
        resp.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith(("/me", "/admin", "/staff", "/applications", "/oauth", "/api/v1")):
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex"
    elif SEPARATE_SITE and resp.headers.get("content-type", "").startswith("text/html"):
        # the public site is the React app on SITE_URL; these server pages would be duplicate content
        resp.headers["X-Robots-Tag"] = "noindex, follow"
    return resp


app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")
app.include_router(public.router)
app.include_router(account.router)
app.include_router(admin.router)
app.include_router(staff.router)
app.include_router(oauth_routes.router)
app.include_router(api_v1.router)
app.include_router(admin_api.router)
app.include_router(gateway.router)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    if exc.status_code in (301, 302, 303, 307):
        return HTMLResponse("", status_code=exc.status_code, headers=exc.headers)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": {"code": exc.status_code, "message": str(exc.detail)}}, status_code=exc.status_code)
    msg = {404: "ไม่พบหน้าที่ต้องการ"}.get(exc.status_code, str(exc.detail))
    return templates.TemplateResponse(request, "error.html", {"code": exc.status_code, "message": msg, "user": None,
                                                              "csrf": "", "messages": []}, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled error on %s", request.url.path)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": {"code": 500, "message": "ระบบขัดข้อง กรุณาลองใหม่อีกครั้ง"}}, status_code=500)
    return templates.TemplateResponse(request, "error.html", {"code": 500, "message": "ระบบขัดข้อง กรุณาลองใหม่อีกครั้ง",
                                                              "user": None, "csrf": "", "messages": []}, status_code=500)
