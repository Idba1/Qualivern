"""Shared HTTPS boundary for the native API and browser client."""

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import automation, auth, cases, defects, impact, oauth, readiness, regression, reports, requirements, reviews, runs, trace, validations, workspaces
from app.core import Problem, audit
from app.database import runtime_engine


app = FastAPI(title="Qualivern", openapi_url=None, redirect_slashes=False)
app.include_router(automation.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(oauth.router, prefix="/api/v1")
app.include_router(workspaces.router, prefix="/api/v1")
app.include_router(requirements.router, prefix="/api/v1")
app.include_router(cases.router, prefix="/api/v1")
app.include_router(validations.router, prefix="/api/v1")
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(trace.router, prefix="/api/v1")
app.include_router(impact.router, prefix="/api/v1")
app.include_router(runs.router, prefix="/api/v1")
app.include_router(defects.router, prefix="/api/v1")
app.include_router(regression.router, prefix="/api/v1")
app.include_router(readiness.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")


def problem_response(request: Request, exc: Problem):
    data = dict(type=f"urn:qualivern:problem:{exc.code}", status=exc.status,
                code=exc.code, title=exc.title, correlationId=str(request.state.correlation_id))
    if exc.errors:
        data["errors"] = exc.errors
    return JSONResponse(data, status_code=exc.status, headers=exc.headers,
                        media_type="application/problem+json")


@app.exception_handler(Problem)
def denied(request: Request, exc: Problem):
    # The failed transaction has rolled back. Keep identifiers, never submitted values.
    if exc.status in (401, 403, 404, 409, 412, 428, 429):
        try:
            with Session(runtime_engine()) as db, db.begin():
                operation = getattr(request.scope.get("route"), "operation_id", None)
                audit(db, request, operation or "request", denial=exc.code,
                      actor_id=getattr(request.state, "actor_id", None))
        except (SQLAlchemyError, RuntimeError):
            return problem_response(request, Problem(503, "audit_unavailable"))
    return problem_response(request, exc)


@app.exception_handler(SQLAlchemyError)
def database_error(request, exc):
    if isinstance(exc, DBAPIError) and getattr(exc.orig, "sqlstate", None) in ("55P03", "40P01"):
        return problem_response(request, Problem(409, "operation_busy"))
    return problem_response(request, Problem(503, "database_unavailable"))


@app.exception_handler(HTTPException)
def http_error(request, exc):
    return problem_response(request, Problem(exc.status_code, "http_error"))


@app.exception_handler(RequestValidationError)
def validation_error(request, exc):
    errors = []
    for failure in exc.errors():
        if failure["type"] == "json_invalid":
            return problem_response(request, Problem(400, "invalid_json"))
        parts = [str(v).replace("~", "~0").replace("/", "~1") for v in failure["loc"][1:]]
        # Never echo attacker-controlled names of unexpected properties.
        if failure["type"] == "extra_forbidden":
            parts = []
        errors.append({"pointer": "".join("/" + p for p in parts), "code": failure["type"]})
    return problem_response(request, Problem(422, "invalid_input", errors=errors))


@app.middleware("http")
async def boundary(request: Request, call_next):
    request.state.correlation_id = uuid4()
    if request.url.scheme != "https" or request.url.hostname not in {"localhost", "127.0.0.1"}:
        response = problem_response(request, Problem(403, "https_required"))
    elif (request.method in ("POST", "PUT") and
          request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json"):
        response = problem_response(request, Problem(415, "unsupported_media_type"))
    else:
        response = await call_next(request)
    response.headers.update({
        "Cache-Control": "no-store", "X-Correlation-Id": str(request.state.correlation_id),
        "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; "
                                   "frame-ancestors 'none'; form-action 'self'; "
                                   "img-src 'self' data:; style-src 'self' 'unsafe-inline'",
    })
    return response


WEB = Path(__file__).resolve().parents[3] / "apps/web/dist"
app.mount("/assets", StaticFiles(directory=WEB / "assets", check_dir=False), name="web_assets")


@app.get("/", include_in_schema=False)
def index():
    if not (WEB / "index.html").is_file():
        raise Problem(503, "build_web_client")
    return FileResponse(WEB / "index.html")
