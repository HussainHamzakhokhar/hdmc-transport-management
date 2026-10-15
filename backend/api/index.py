"""Vercel serverless entrypoint — re-exports the FastAPI ASGI app so
Vercel's Python builder can wrap it as a function. Every request (see
vercel.json's catch-all rewrite) is routed here; FastAPI's own router
handles path matching from there exactly as it does under uvicorn."""
from app.main import app  # noqa: F401
