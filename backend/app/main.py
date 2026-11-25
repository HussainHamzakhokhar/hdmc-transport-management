import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .api.v1.router import api_router
from .core.errors import http_exception_handler, validation_exception_handler
from .core.limiter import limiter
from .core.middleware import RequestLoggingMiddleware, SecurityHeadersMiddleware

# Optional Sentry
if settings.SENTRY_DSN:
    try:
        import sentry_sdk
        sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
    except ImportError:
        pass

ON_VERCEL = bool(os.environ.get("VERCEL"))

# Never run in production with the sample / a short signing key: anyone who
# knows it could forge a login for any account.
if ON_VERCEL and (len(settings.SECRET_KEY) < 32 or settings.SECRET_KEY.startswith("change-this")):
    raise RuntimeError("SECRET_KEY is missing or too weak — refusing to start")

# The interactive API docs list every endpoint; useful locally, but there's no
# reason to hand that map to strangers on the live server.
SHOW_DOCS = settings.DEBUG or not ON_VERCEL

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/api/docs" if SHOW_DOCS else None,
    redoc_url="/api/redoc" if SHOW_DOCS else None,
    openapi_url="/api/openapi.json" if SHOW_DOCS else None,
)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],  # lets the browser read Excel file names
)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

if not settings.CLOUDINARY_URL:
    # Local-disk storage needs its directory; skip entirely when Cloudinary
    # is configured (Vercel's filesystem is read-only outside /tmp anyway).
    os.makedirs(settings.STORAGE_PATH, exist_ok=True)

app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["Health"])
def root():
    return {"name": "HDMC API", "status": "running"}


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok"}
