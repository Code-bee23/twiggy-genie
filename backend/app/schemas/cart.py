from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=0, le=50)


class CartItemOut(BaseModel):
    item_id: str
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    unit_price: float
    quantity: int
    line_total: float
    prep_minutes: int


class CartOut(BaseModel):
    cart_id: str
    user_id: str
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    version: int
    items: List[CartItemOut] = Field(default_factory=list)
    item_count: int = 0
    subtotal: float = 0.0
    delivery_fee: float = 0.0
    total: float = 0.0
    estimated_eta_minutes: Optional[int] = None
    distance_km: Optional[float] = None
    requires_high_value_confirm: bool = False
    warnings: List[str] = Field(default_factory=list)
    validation_errors: List[str] = Field(default_factory=list)
