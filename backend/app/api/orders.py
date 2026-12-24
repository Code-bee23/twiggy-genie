from __future__ import annotations

import asyncio
import json
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user
from app.core.database import SessionLocal, get_db
from app.models.user import User
from app.schemas.order import (
    OrderCancelRequest,
    OrderOut,
    OrderPlaceRequest,
    OrderPreviewOut,
    OrderPreviewRequest,
)
from app.services.order_service import (
    cancel_user_order,
    get_user_order,
    list_user_orders,
    place_order,
    preview_order,
)

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("/preview", response_model=OrderPreviewOut)
def create_order_preview(
    payload: OrderPreviewRequest = OrderPreviewRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return preview_order(db, current_user, delivery_address=payload.delivery_address)


@router.post("/place", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def submit_order(
    payload: OrderPlaceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = place_order(
        db,
        current_user,
        confirmation_id=payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
    )
    return OrderOut.model_validate(order)


@router.get("", response_model=List[OrderOut])
def get_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = list_user_orders(db, current_user)
    return [OrderOut.model_validate(o) for o in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_user_order(db, current_user, order_id)
    return OrderOut.model_validate(order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    payload: OrderCancelRequest = OrderCancelRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = cancel_user_order(
        db,
        current_user,
        order_id,
        reason=payload.reason or "Cancelled by user",
    )
    return OrderOut.model_validate(order)


@router.get("/{order_id}/events")
async def stream_order_events(
    order_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """SSE endpoint for live order status tracking."""
    # Verify existence and ownership immediately before opening stream.
    get_user_order(db, current_user, order_id)
    uid = current_user.id

    async def event_generator():
        last_status = None
        for _ in range(120):
            if await request.is_disconnected():
                break
            poll_db = SessionLocal()
            try:
                user_obj = poll_db.get(User, uid)
                if not user_obj:
                    break
                order_obj = get_user_order(poll_db, user_obj, order_id)
                out = OrderOut.model_validate(order_obj)
                if out.status != last_status:
                    last_status = out.status
                    yield {
                        "event": "status",
                        "data": json.dumps(out.model_dump(mode="json")),
                    }
                if out.status in ("DELIVERED", "CANCELLED"):
                    yield {"event": "done", "data": json.dumps({"status": out.status})}
                    break
            finally:
                poll_db.close()
            await asyncio.sleep(2)

    return EventSourceResponse(event_generator())
