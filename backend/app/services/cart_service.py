from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import List, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.eta import calculate_delivery_eta
from app.guardrails import validate_dish_for_user, validate_order_total
from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.order import OrderConfirmation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.cart import CartItemOut, CartOut


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if not cart:
        cart = Cart(user_id=user.id, version=1)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def invalidate_user_confirmations(db: Session, user_id: str) -> None:
    """Invalidate all unused order confirmations whenever the user's cart mutates."""
    (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used.is_(False),
            OrderConfirmation.invalidated.is_(False),
        )
        .update({"invalidated": True}, synchronize_session=False)
    )


def _bump_cart_version(db: Session, cart: Cart) -> None:
    cart.version = int(cart.version or 1) + 1
    cart.updated_at = datetime.now(timezone.utc)
    invalidate_user_confirmations(db, cart.user_id)


def compute_delivery_fee(subtotal: float) -> float:
    if subtotal <= 0:
        return 0.0
    if subtotal >= float(settings.free_delivery_threshold):
        return 0.0
    return float(settings.delivery_fee_rupees)


def build_cart_snapshot_hash(items: List[CartItemOut], restaurant_id: str | None) -> str:
    payload = {
        "restaurant_id": restaurant_id,
        "items": [
            {"dish_id": i.dish_id, "quantity": i.quantity, "unit_price": round(i.unit_price, 2)}
            for i in sorted(items, key=lambda x: x.dish_id)
        ],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def serialize_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_cart(db, user)
    cart_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).order_by(CartItem.created_at.asc()).all()

    items_out: List[CartItemOut] = []
    subtotal = 0.0
    max_prep = 0
    restaurant: Restaurant | None = None
    validation_errors: List[str] = []

    for ci in cart_items:
        dish = db.get(Dish, ci.dish_id)
        if not dish:
            continue
        rest = db.get(Restaurant, dish.restaurant_id)
        if restaurant is None and rest is not None:
            restaurant = rest

        vres = validate_dish_for_user(user, dish, restaurant=rest, check_open=True)
        if not vres.valid:
            validation_errors.extend(vres.errors)

        line_total = round(float(dish.price) * int(ci.quantity), 2)
        subtotal = round(subtotal + line_total, 2)
        max_prep = max(max_prep, int(dish.prep_minutes))

        items_out.append(
            CartItemOut(
                item_id=ci.id,
                dish_id=dish.id,
                dish_name=dish.name,
                restaurant_id=dish.restaurant_id,
                restaurant_name=rest.name if rest else dish.restaurant_id,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens or []),
                unit_price=round(float(dish.price), 2),
                quantity=int(ci.quantity),
                line_total=line_total,
                prep_minutes=int(dish.prep_minutes),
            )
        )

    delivery_fee = compute_delivery_fee(subtotal)
    total = round(subtotal + delivery_fee, 2)

    eta_minutes = None
    distance_km = None
    if restaurant is not None and items_out:
        eta = calculate_delivery_eta(max_prep, restaurant.lat, restaurant.lng, user.lat, user.lng)
        eta_minutes = eta["delivery_eta_minutes"]
        distance_km = eta["distance_km"]

    tot_val = validate_order_total(user, total) if items_out else None
    warnings = list(tot_val.warnings) if tot_val else []
    if tot_val and not tot_val.valid:
        validation_errors.extend(tot_val.errors)

    return CartOut(
        cart_id=cart.id,
        user_id=user.id,
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        restaurant_is_open=restaurant.is_open if restaurant else None,
        version=int(cart.version or 1),
        items=items_out,
        item_count=sum(i.quantity for i in items_out),
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
        estimated_eta_minutes=eta_minutes,
        distance_km=distance_km,
        requires_high_value_confirm=bool(tot_val and tot_val.requires_high_value_confirm),
        warnings=warnings,
        validation_errors=validation_errors,
    )


def add_item_to_cart(db: Session, user: User, dish_id: str, quantity: int) -> CartOut:
    if quantity < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be at least 1.",
        )

    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{dish.restaurant_id}' not found.",
        )

    # Hard backend guardrails: open restaurant, diet, allergens
    vres = validate_dish_for_user(user, dish, restaurant=restaurant, check_open=True)
    if not vres.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(vres.errors),
        )

    cart = get_or_create_cart(db, user)
    existing_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if existing_items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        current_rest = db.get(Restaurant, cart.restaurant_id)
        current_name = current_rest.name if current_rest else cart.restaurant_id
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Your cart currently has items from '{current_name}' ({cart.restaurant_id}). "
                f"Clear your cart before adding dishes from '{restaurant.name}' ({restaurant.id})."
            ),
        )

    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        .first()
    )
    if item:
        item.quantity = int(item.quantity) + int(quantity)
    else:
        item = CartItem(cart_id=cart.id, dish_id=dish.id, quantity=int(quantity))
        db.add(item)

    cart.restaurant_id = dish.restaurant_id
    _bump_cart_version(db, cart)
    db.commit()
    return serialize_cart(db, user)


def update_cart_item(db: Session, user: User, item_id: str, quantity: int) -> CartOut:
    cart = get_or_create_cart(db, user)
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.id == item_id)
        .first()
    )
    # Also allow matching by dish_id for convenience in multi-turn edits
    if not item:
        item = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id, CartItem.dish_id == item_id.strip().upper())
            .first()
        )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cart item '{item_id}' not found in your cart.",
        )

    if quantity <= 0:
        db.delete(item)
        db.flush()
        remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
        if remaining == 0:
            cart.restaurant_id = None
    else:
        dish = db.get(Dish, item.dish_id)
        rest = db.get(Restaurant, dish.restaurant_id) if dish else None
        if dish:
            vres = validate_dish_for_user(user, dish, restaurant=rest, check_open=True)
            if not vres.valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=" ".join(vres.errors),
                )
        item.quantity = int(quantity)

    _bump_cart_version(db, cart)
    db.commit()
    return serialize_cart(db, user)


def remove_cart_item(db: Session, user: User, item_id: str) -> CartOut:
    return update_cart_item(db, user, item_id, quantity=0)


def clear_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_cart(db, user)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    _bump_cart_version(db, cart)
    db.commit()
    return serialize_cart(db, user)
