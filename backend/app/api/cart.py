from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartOut
from app.services.cart_service import (
    add_item_to_cart,
    clear_cart,
    remove_cart_item,
    serialize_cart,
    update_cart_item,
)

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("", response_model=CartOut)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_cart(db, current_user)


@router.post("/items", response_model=CartOut)
def add_cart_item(
    payload: CartItemAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return add_item_to_cart(db, current_user, dish_id=payload.dish_id, quantity=payload.quantity)


@router.put("/items/{item_id}", response_model=CartOut)
def edit_cart_item(
    item_id: str,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_cart_item(db, current_user, item_id=item_id, quantity=payload.quantity)


@router.delete("/items/{item_id}", response_model=CartOut)
def delete_cart_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return remove_cart_item(db, current_user, item_id=item_id)


@router.delete("", response_model=CartOut)
def empty_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return clear_cart(db, current_user)
