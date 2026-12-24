from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DishOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: float
    prep_minutes: int
    rating: float
    delivery_eta_minutes: Optional[int] = None
    distance_km: Optional[float] = None
    safe_for_user: bool = True
    safety_warnings: List[str] = Field(default_factory=list)


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: Optional[float] = None
    travel_minutes: Optional[int] = None
    min_delivery_eta_minutes: Optional[int] = None
    matching_dishes: Optional[List[DishOut]] = None


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: List[DishOut]
    total_dishes: int
    filtered_safe_count: int
