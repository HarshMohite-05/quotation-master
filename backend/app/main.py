"""Nirmaan Quotation Master API.

Run from the project root:
    .venv312/bin/uvicorn backend.app.main:app --port 8000 --reload
In production the built React app (frontend/dist) is served from the same origin.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from . import bootstrap  # noqa: F401  (sets sys.path and DATABASE_URL before core imports)

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .bootstrap import ROOT
from .routers import auth, people, quotations, vendor
from .security import current_user, set_session


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap.init()
    yield


app = FastAPI(title="Nirmaan Quotation Master API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(PermissionError)
async def permission_denied(_request: Request, exc: PermissionError):
    return JSONResponse({"detail": str(exc) or "Permission denied."}, status_code=403)


@app.middleware("http")
async def slide_session(request: Request, call_next):
    response = await call_next(request)
    user = getattr(request.state, "user", None)
    # Active users stay signed in; 30 idle minutes ends the session. Skip if the
    # route already set or cleared the cookie (login, logout, password change).
    if user is not None and response.status_code < 400 and "set-cookie" not in response.headers:
        set_session(response, user, request)
    return response


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta(user=Depends(current_user)):
    from config.settings import cities, company
    from quotation_formats.registry import list_formats

    return {
        "company": {k: company().get(k) for k in ("name", "short_name", "tagline")},
        "cities": [{"id": k, "label": v.get("label", k.title())} for k, v in cities().items()],
        "formats": list_formats(),
    }


for module in (auth, quotations, vendor, people):
    app.include_router(module.router)


DIST = ROOT / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found."}, status_code=404)
        target = (DIST / path).resolve()
        if path and target.is_file() and DIST.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
