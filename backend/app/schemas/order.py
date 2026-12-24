from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class OrderPreviewRequest(BaseModel):
    delivery_address: Optional[str] = Field(default=None, max_length=500)


class OrderPreviewItem(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    unit_price: float
    quantity: int
    line_total: float
    prep_minutes: int


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    items: List[OrderPreviewItem]
    subtotal: float
    delivery_fee: float
    total: float
    eta_minutes: int
    distance_km: float
    expires_at: datetime
    requires_high_value_confirm: bool = False
    high_value_message: Optional[str] = None
    message: str


class OrderPlaceRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=6, max_length=128)
    high_value_confirmed: bool = False


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    unit_price: float
    quantity: int
    line_total: float
    prep_minutes: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    confirmation_id: Optional[str] = None
    status: str
    status_history: List[Dict[str, Any]] = Field(default_factory=list)
    delivery_address: str
    city: str
    subtotal: float
    delivery_fee: float
    total: float
    eta_minutes: int
    distance_km: float
    cancelled_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemOut] = Field(default_factory=list)


class OrderCancelRequest(BaseModel):
    reason: Optional[str] = Field(default="Cancelled by user", max_length=300)
