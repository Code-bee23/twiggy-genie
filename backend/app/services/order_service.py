from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.guardrails import validate_dish_for_user, validate_order_total
from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.order import Order, OrderConfirmation, OrderItem
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.order import OrderPreviewItem, OrderPreviewOut
from app.services.cart_service import (
    build_cart_snapshot_hash,
    get_or_create_cart,
    invalidate_user_confirmations,
    serialize_cart,
)

ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def preview_order(
    db: Session,
    user: User,
    delivery_address: Optional[str] = None,
) -> OrderPreviewOut:
    cart_out = serialize_cart(db, user)
    if not cart_out.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty. Add items before previewing an order.",
        )

    rest = db.get(Restaurant, cart_out.restaurant_id)
    if not rest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant for cart items not found.",
        )
    if not rest.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{rest.name}' ({rest.id}) is currently closed and cannot accept orders.",
        )

    # Revalidate every item against user's dietary/allergen constraints
    for item in cart_out.items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{item.dish_id}' is no longer available.",
            )
        vres = validate_dish_for_user(user, dish, restaurant=rest, check_open=True)
        if not vres.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=" ".join(vres.errors),
            )

    tot_val = validate_order_total(user, cart_out.total)
    if not tot_val.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(tot_val.errors),
        )

    # Invalidate older unused confirmations so only the latest preview is active
    invalidate_user_confirmations(db, user.id)

    address = (delivery_address or "").strip() or user.delivery_address or f"{user.city} City Center"
    snapshot_hash = build_cart_snapshot_hash(cart_out.items, rest.id)
    confirmation_id = f"CNF-{secrets.token_urlsafe(18)}"
    expires_at = _utcnow() + timedelta(seconds=int(settings.confirmation_ttl_seconds))

    preview_items = [
        OrderPreviewItem(
            dish_id=i.dish_id,
            dish_name=i.dish_name,
            veg_type=i.veg_type,
            jain_friendly=i.jain_friendly,
            spice_level=i.spice_level,
            allergens=i.allergens,
            unit_price=i.unit_price,
            quantity=i.quantity,
            line_total=i.line_total,
            prep_minutes=i.prep_minutes,
        )
        for i in cart_out.items
    ]

    conf = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_version=cart_out.version,
        cart_snapshot_hash=snapshot_hash,
        items_snapshot=[p.model_dump() for p in preview_items],
        restaurant_id=rest.id,
        delivery_address=address,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        total=cart_out.total,
        eta_minutes=cart_out.estimated_eta_minutes or 30,
        requires_high_value_confirm=tot_val.requires_high_value_confirm,
        expires_at=expires_at,
        used=False,
        invalidated=False,
    )
    db.add(conf)
    db.commit()

    hv_msg = None
    msg = (
        f"Order preview ready for ₹{cart_out.total:.2f} from {rest.name}. "
        f"Please confirm to place the order using confirmation_id '{confirmation_id}'."
    )
    if tot_val.requires_high_value_confirm:
        hv_msg = (
            f"This order totals ₹{cart_out.total:.2f}, which exceeds ₹{settings.high_value_threshold:.0f}. "
            "Explicit additional confirmation is required before placing this order."
        )
        msg = f"{msg} WARNING: {hv_msg}"

    return OrderPreviewOut(
        confirmation_id=confirmation_id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        delivery_address=address,
        items=preview_items,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        total=cart_out.total,
        eta_minutes=cart_out.estimated_eta_minutes or 30,
        distance_km=cart_out.distance_km or 0.0,
        expires_at=expires_at,
        requires_high_value_confirm=tot_val.requires_high_value_confirm,
        high_value_message=hv_msg,
        message=msg,
    )


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> Order:
    cid = (confirmation_id or "").strip()
    if not cid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid confirmation_id from preview_order is required to place an order.",
        )

    conf = db.get(OrderConfirmation, cid)
    if not conf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid confirmation_id. Call preview_order first to generate a confirmation ID.",
        )

    # Strict ownership check
    if conf.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This confirmation_id does not belong to the authenticated user.",
        )

    # Single-use / duplicate prevention
    if conf.used:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This confirmation_id has already been used (order {conf.resulting_order_id or 'unknown'}).",
        )

    # Invalidated by cart change or newer preview
    if conf.invalidated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This confirmation_id was invalidated because the cart changed. Call preview_order again.",
        )

    # Expiration check
    if _as_utc(conf.expires_at) <= _utcnow():
        conf.invalidated = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This confirmation_id has expired. Call preview_order again to get a fresh confirmation ID.",
        )

    # Verify live cart still matches the previewed cart snapshot
    cart = get_or_create_cart(db, user)
    cart_out = serialize_cart(db, user)
    if not cart_out.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your cart is empty. Add items and call preview_order again.",
        )

    live_hash = build_cart_snapshot_hash(cart_out.items, cart_out.restaurant_id)
    if int(cart.version) != int(conf.cart_version) or live_hash != conf.cart_snapshot_hash:
        conf.invalidated = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart contents changed after preview_order. Please preview and confirm again.",
        )

    # Re-check restaurant availability immediately before placing order
    rest = db.get(Restaurant, cart_out.restaurant_id)
    if not rest or not rest.is_open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{rest.name if rest else conf.restaurant_id}' is currently closed and cannot accept orders.",
        )

    # Re-validate every dish against diet and allergen guardrails from authoritative DB records
    authoritative_subtotal = 0.0
    for item in cart_out.items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dish '{item.dish_id}' is no longer available.",
            )
        vres = validate_dish_for_user(user, dish, restaurant=rest, check_open=True)
        if not vres.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=" ".join(vres.errors),
            )
        authoritative_subtotal = round(authoritative_subtotal + float(dish.price) * int(item.quantity), 2)

    delivery_fee = cart_out.delivery_fee
    authoritative_total = round(authoritative_subtotal + delivery_fee, 2)

    if abs(authoritative_total - float(conf.total)) > 0.01:
        conf.invalidated = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Item prices changed since preview_order. Please preview and confirm again.",
        )

    # Re-validate budget & high-value threshold
    tot_val = validate_order_total(user, authoritative_total)
    if not tot_val.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(tot_val.errors),
        )
    if tot_val.requires_high_value_confirm and not high_value_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order total ₹{authoritative_total:.2f} exceeds ₹{settings.high_value_threshold:.0f}. "
                "Explicit extra confirmation (high_value_confirmed=true) is required."
            ),
        )

    now = _utcnow()
    order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        confirmation_id=conf.confirmation_id,
        status="PLACED",
        status_history=[{"status": "PLACED", "timestamp": now.isoformat()}],
        delivery_address=conf.delivery_address,
        city=user.city,
        subtotal=authoritative_subtotal,
        delivery_fee=delivery_fee,
        total=authoritative_total,
        eta_minutes=cart_out.estimated_eta_minutes or 30,
        distance_km=cart_out.distance_km or 0.0,
        created_at=now,
        updated_at=now,
        last_transition_at=now,
    )
    db.add(order)
    db.flush()

    # Create immutable item & price snapshot
    for item in cart_out.items:
        dish = db.get(Dish, item.dish_id)
        unit_price = round(float(dish.price), 2)
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens or []),
                unit_price=unit_price,
                quantity=int(item.quantity),
                line_total=round(unit_price * int(item.quantity), 2),
                prep_minutes=int(dish.prep_minutes),
            )
        )

    # Mark confirmation single-use consumed & clear cart
    conf.used = True
    conf.resulting_order_id = order.id
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version = int(cart.version or 1) + 1
    invalidate_user_confirmations(db, user.id)

    db.commit()
    db.refresh(order)
    return order


def list_user_orders(db: Session, user: User) -> List[Order]:
    return (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )


def get_user_order(db: Session, user: User, order_id: str) -> Order:
    oid = (order_id or "").strip().upper()
    order = db.get(Order, oid)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found.",
        )
    if order.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this order.",
        )
    return order


def cancel_user_order(
    db: Session,
    user: User,
    order_id: str,
    reason: str = "Cancelled by user",
) -> Order:
    order = get_user_order(db, user, order_id)
    if order.status == "CANCELLED":
        return order
    if order.status == "DELIVERED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Delivered orders cannot be cancelled.",
        )
    if order.status == "OUT_FOR_DELIVERY":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Orders that are already out for delivery cannot be cancelled.",
        )

    now = _utcnow()
    history = list(order.status_history or [])
    history.append({"status": "CANCELLED", "timestamp": now.isoformat(), "reason": reason})
    order.status = "CANCELLED"
    order.cancelled_reason = reason
    order.status_history = history
    order.updated_at = now
    order.last_transition_at = now
    db.commit()
    db.refresh(order)
    return order


def advance_order_statuses(db: Session, stage_seconds: int | None = None) -> int:
    """
    Advance eligible active orders to the next lifecycle stage.
    Never advances CANCELLED or DELIVERED orders.
    """
    interval = stage_seconds if stage_seconds is not None else int(settings.order_stage_seconds)
    now = _utcnow()
    active_orders = (
        db.query(Order)
        .filter(Order.status.in_(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]))
        .all()
    )
    advanced = 0
    for order in active_orders:
        last_dt = _as_utc(order.last_transition_at or order.created_at)
        elapsed = (now - last_dt).total_seconds()
        if elapsed < interval:
            continue
        idx = ORDER_LIFECYCLE.index(order.status)
        if idx + 1 >= len(ORDER_LIFECYCLE):
            continue
        next_status = ORDER_LIFECYCLE[idx + 1]
        history = list(order.status_history or [])
        history.append({"status": next_status, "timestamp": now.isoformat()})
        order.status = next_status
        order.status_history = history
        order.updated_at = now
        order.last_transition_at = now
        advanced += 1

    if advanced:
        db.commit()
    return advanced
