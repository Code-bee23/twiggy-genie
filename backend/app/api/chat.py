from __future__ import annotations

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from agents.genie import run_genie_turn
from agents.memory import (
    get_conversation_history,
    get_or_create_conversation,
    save_message,
)
from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas.chat import (
    ChatRequest,
    ConversationDetailOut,
    ConversationSummaryOut,
)

router = APIRouter(tags=["chat"])


@router.get("/api/conversations", response_model=List[ConversationSummaryOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(50)
        .all()
    )
    return [ConversationSummaryOut.model_validate(c) for c in rows]


@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if conv.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return ConversationDetailOut.model_validate(conv)


@router.delete("/api/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if conv.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    db.delete(conv)
    db.commit()
    return {"ok": True}


@router.post("/api/chat")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bearer_token = getattr(request.state, "bearer_token", "")
    conv = get_or_create_conversation(
        db,
        current_user,
        conversation_id=payload.conversation_id,
        first_message=payload.message,
    )
    history = get_conversation_history(db, conv, max_messages=16)
    save_message(db, conv, role="user", content=payload.message)
    conv_id = conv.id
    user_id = current_user.id

    async def event_gen():
        final_content = ""
        final_trace = []
        final_meta = {}
        try:
            async for ev in run_genie_turn(
                user=current_user,
                bearer_token=bearer_token,
                user_message=payload.message,
                history=history,
                conversation_id=conv_id,
                use_remote_http=False,
            ):
                if ev["event"] == "done":
                    final_content = ev["data"].get("content", "")
                    final_trace = ev["data"].get("tool_trace", [])
                    final_meta = {
                        "provider": ev["data"].get("provider"),
                        "model": ev["data"].get("model"),
                        "usage": ev["data"].get("usage"),
                    }
                    # Save assistant turn before emitting done event so DB stays in sync.
                    save_db = SessionLocal()
                    try:
                        c_obj = save_db.get(Conversation, conv_id)
                        if c_obj:
                            msg_obj = save_message(
                                save_db,
                                c_obj,
                                role="assistant",
                                content=final_content,
                                tool_trace=final_trace,
                                meta=final_meta,
                            )
                            ev["data"]["message_id"] = msg_obj.id
                    finally:
                        save_db.close()

                yield {
                    "event": ev["event"],
                    "data": json.dumps(ev["data"], ensure_ascii=False),
                }
        except Exception as exc:
            yield {
                "event": "error",
                "data": json.dumps({"message": str(exc)}),
            }

    return EventSourceResponse(event_gen())
