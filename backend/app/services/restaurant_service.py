from __future__ import annotations

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.eta import calculate_delivery_eta, calculate_travel_minutes
from app.guardrails import (
    check_diet_compatibility,
    find_allergen_conflicts,
    normalize_diet,
    validate_dish_for_user,
)
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.restaurant import DishOut, MenuOut, RestaurantOut


def _serialize_dish(
    dish: Dish,
    restaurant: Restaurant,
    user: User | None = None,
) -> DishOut:
    eta_info = None
    safe = True
    warnings: List[str] = []
    if user is not None:
        eta_info = calculate_delivery_eta(
            dish.prep_minutes, restaurant.lat, restaurant.lng, user.lat, user.lng
        )
        vres = validate_dish_for_user(user, dish, restaurant=restaurant, check_open=False)
        safe = vres.valid
        warnings = vres.errors

    return DishOut(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens or []),
        price=float(dish.price),
        prep_minutes=int(dish.prep_minutes),
        rating=float(dish.rating),
        delivery_eta_minutes=eta_info["delivery_eta_minutes"] if eta_info else None,
        distance_km=eta_info["distance_km"] if eta_info else None,
        safe_for_user=safe,
        safety_warnings=warnings,
    )


def _dish_matches_diet(diet: str, dish: Dish) -> bool:
    return check_diet_compatibility(diet, dish.veg_type, dish.jain_friendly) is None


def search_restaurants(
    db: Session,
    user: User | None = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    veg_only: bool = False,
    min_rating: Optional[float] = None,
    max_price: Optional[float] = None,
    max_delivery_minutes: Optional[int] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    query: Optional[str] = None,
    open_only: bool = True,
    limit: int = 20,
    include_dishes: bool = True,
) -> List[RestaurantOut]:
    q = db.query(Restaurant)

    effective_city = city.strip() if city else (user.city if user else None)
    if effective_city:
        q = q.filter(func.lower(Restaurant.city) == effective_city.lower())
    if cuisine:
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= float(min_rating))
    if open_only:
        q = q.filter(Restaurant.is_open.is_(True))

    restaurants = q.order_by(Restaurant.rating.desc()).all()

    # Determine effective diet filter: always respect user's profile diet even if a looser diet is asked.
    requested_diet = None
    if diet:
        requested_diet = normalize_diet(diet)
    elif veg_only:
        requested_diet = "veg"

    user_allergens = list(user.allergens or []) if user else []
    user_diet = user.diet if user else None

    results: List[RestaurantOut] = []
    q_text = query.strip().lower() if query else None

    for rest in restaurants:
        distance_km = None
        travel_minutes = None
        if user is not None:
            distance_km, travel_minutes = calculate_travel_minutes(
                rest.lat, rest.lng, user.lat, user.lng
            )

        dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id).all()
        matched: List[DishOut] = []

        for d in dishes:
            # Always filter out dishes violating the authenticated user's profile allergens or diet.
            if user_allergens and find_allergen_conflicts(user_allergens, d.allergens):
                continue
            if user_diet and not _dish_matches_diet(user_diet, d):
                continue
            if requested_diet and not _dish_matches_diet(requested_diet, d):
                continue
            if max_price is not None and float(d.price) > float(max_price):
                continue
            if spice_level is not None and int(d.spice_level) != int(spice_level):
                continue
            if min_spice_level is not None and int(d.spice_level) < int(min_spice_level):
                continue
            if max_spice_level is not None and int(d.spice_level) > int(max_spice_level):
                continue

            eta_minutes = (int(d.prep_minutes) + travel_minutes) if travel_minutes is not None else int(d.prep_minutes)
            if max_delivery_minutes is not None and eta_minutes > int(max_delivery_minutes):
                continue

            if q_text:
                in_rest = q_text in rest.name.lower() or q_text in rest.cuisine.lower()
                in_dish = q_text in d.name.lower()
                if not in_rest and not in_dish:
                    continue

            matched.append(_serialize_dish(d, rest, user=user))

        has_dish_filters = any(
            x is not None for x in (requested_diet, user_diet, max_price, max_delivery_minutes, spice_level, min_spice_level, max_spice_level, q_text)
        ) or bool(user_allergens)

        if has_dish_filters and not matched:
            continue

        # Sort matching dishes by rating desc, then price asc
        matched.sort(key=lambda x: (-x.rating, x.price))
        min_eta = min((d.delivery_eta_minutes for d in matched if d.delivery_eta_minutes is not None), default=None)

        results.append(
            RestaurantOut(
                id=rest.id,
                name=rest.name,
                city=rest.city,
                cuisine=rest.cuisine,
                description=rest.description,
                lat=rest.lat,
                lng=rest.lng,
                rating=rest.rating,
                open_hours=rest.open_hours,
                is_open=rest.is_open,
                price_band=rest.price_band,
                distance_km=distance_km,
                travel_minutes=travel_minutes,
                min_delivery_eta_minutes=min_eta,
                matching_dishes=matched[:8] if include_dishes else None,
            )
        )

    # Sort by rating desc, then min ETA asc
    results.sort(key=lambda r: (-r.rating, r.min_delivery_eta_minutes if r.min_delivery_eta_minutes is not None else 999))
    return results[: max(1, min(limit, 120))]


def get_restaurant(db: Session, restaurant_id: str, user: User | None = None) -> RestaurantOut:
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if not rest:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    distance_km = None
    travel_minutes = None
    if user is not None:
        distance_km, travel_minutes = calculate_travel_minutes(rest.lat, rest.lng, user.lat, user.lng)

    return RestaurantOut(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=rest.description,
        lat=rest.lat,
        lng=rest.lng,
        rating=rest.rating,
        open_hours=rest.open_hours,
        is_open=rest.is_open,
        price_band=rest.price_band,
        distance_km=distance_km,
        travel_minutes=travel_minutes,
    )


def get_restaurant_menu(db: Session, restaurant_id: str, user: User | None = None) -> MenuOut:
    rest_model = db.get(Restaurant, restaurant_id.strip().upper())
    if not rest_model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    dishes = db.query(Dish).filter(Dish.restaurant_id == rest_model.id).order_by(Dish.id.asc()).all()
    serialized = [_serialize_dish(d, rest_model, user=user) for d in dishes]
    safe_count = sum(1 for d in serialized if d.safe_for_user)
    rest_out = get_restaurant(db, rest_model.id, user=user)
    return MenuOut(
        restaurant=rest_out,
        dishes=serialized,
        total_dishes=len(serialized),
        filtered_safe_count=safe_count,
    )
