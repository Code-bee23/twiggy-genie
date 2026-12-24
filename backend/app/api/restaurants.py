from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.restaurant import MenuOut, RestaurantOut
from app.services.restaurant_service import (
    get_restaurant,
    get_restaurant_menu,
    search_restaurants,
)

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("", response_model=List[RestaurantOut])
def list_restaurants(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    veg_only: bool = Query(default=False),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_price: Optional[float] = Query(default=None, ge=0),
    max_delivery_minutes: Optional[int] = Query(default=None, ge=1),
    spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    min_spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    max_spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    q: Optional[str] = Query(default=None),
    open_only: bool = Query(default=True),
    limit: int = Query(default=20, ge=1, le=120),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return search_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        diet=diet,
        veg_only=veg_only,
        min_rating=min_rating,
        max_price=max_price,
        max_delivery_minutes=max_delivery_minutes,
        spice_level=spice_level,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
        query=q,
        open_only=open_only,
        limit=limit,
        include_dishes=True,
    )


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def read_restaurant(
    restaurant_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return get_restaurant(db, restaurant_id, user=current_user)


@router.get("/{restaurant_id}/menu", response_model=MenuOut)
def read_restaurant_menu(
    restaurant_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return get_restaurant_menu(db, restaurant_id, user=current_user)
