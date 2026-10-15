"""Standard API error responses."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: Optional[Dict[str, Any]] = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


def api_error(status_code: int, code: str, message: str, fields: Optional[Dict[str, Any]] = None) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message, "fields": fields or {}}},
    )


async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        body = exc.detail
    else:
        body = {"error": {"code": "HTTP_ERROR", "message": str(exc.detail), "fields": {}}}
    return JSONResponse(status_code=exc.status_code, content=body)


async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = {}
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
        msg = str(err.get("msg", "Invalid value"))
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        fields[loc or "body"] = msg
    # One readable sentence for the screen, e.g. "Phone: Phone must be a Pakistani number…"
    readable = "; ".join(
        f"{k.split('.')[-1].replace('_', ' ').capitalize()}: {v}" for k, v in list(fields.items())[:3]
    ) or "Please check the form"
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": readable,
                "fields": fields,
            }
        },
    )
