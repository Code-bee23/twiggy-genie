from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message
from app.models.order import Order
from app.models.user import User


def get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: Optional[str] = None,
    first_message: Optional[str] = None,
) -> Conversation:
    if conversation_id:
        conv = db.get(Conversation, conversation_id)
        if conv and conv.user_id == user.id:
            return conv

    title = "New Order Chat"
    if first_message:
        trimmed = " ".join(first_message.strip().split())
        title = trimmed[:56] + ("…" if len(trimmed) > 56 else "")

    conv = Conversation(user_id=user.id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_conversation_history(db: Session, conversation: Conversation, max_messages: int = 20) -> List[Dict[str, str]]:
    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc())
        .limit(max_messages)
        .all()
    )
    msgs.reverse()
    return [{"role": m.role, "content": m.content} for m in msgs if m.role in ("user", "assistant")]


def save_message(
    db: Session,
    conversation: Conversation,
    role: str,
    content: str,
    tool_trace: Optional[list] = None,
    meta: Optional[dict] = None,
) -> Message:
    msg = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
        tool_trace=tool_trace or [],
        meta=meta or {},
    )
    db.add(msg)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(msg)
    return msg


def update_preference_memory_from_order(db: Session, user: User, order: Order) -> None:
    """Persist lightweight preference memory from completed/placed orders for 'Order your usual'."""
    prefs = dict(user.preferences or {})
    recent = list(prefs.get("last_order_dishes", []))
    for item in order.items:
        if item.dish_name not in recent:
            recent.insert(0, item.dish_name)
    prefs["last_order_dishes"] = recent[:8]
    prefs["last_restaurant_id"] = order.restaurant_id
    prefs["last_restaurant_name"] = order.restaurant_name
    user.preferences = prefs
    db.commit()
