"""HDMC Assistant (OpenAI chatbot) — signed-in users only."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, oauth2_scheme
from app.assistant import service
from app.core import security as sec

router = APIRouter(prefix="/assistant", tags=["Assistant"])

PER_HOUR = 30
PER_DAY = 120


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4_000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


@router.get("/status")
def assistant_status(current_user: CurrentUser):
    return {"enabled": service.enabled()}


@router.post("/chat")
def assistant_chat(
    request: Request,
    payload: ChatRequest,
    current_user: CurrentUser,
    token: Annotated[str, Depends(oauth2_scheme)],
):
    if not service.enabled():
        raise HTTPException(status_code=503, detail="The assistant isn't switched on yet.")
    question = payload.messages[-1]
    if question.role != "user" or not question.content.strip():
        raise HTTPException(status_code=400, detail="Please type a question.")
    if len(question.content) > service.MAX_MESSAGE_CHARS:
        raise HTTPException(status_code=400, detail="Please keep your question under 1,000 characters.")
    who = str(current_user.id)
    sec.hit(request, "assistant-hour", PER_HOUR, 3600,
            "You've asked a lot of questions — please wait {minutes} min.", ident=who)
    sec.hit(request, "assistant-day", PER_DAY, 86400,
            "Daily question limit reached — please try again in {minutes} min.", ident=who)
    try:
        reply = service.chat(current_user, token, [m.model_dump() for m in payload.messages])
    except service.AssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"reply": reply}
