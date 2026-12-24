from __future__ import annotations

import math

from app.core.config import settings

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance between two GPS coordinates in kilometers."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def calculate_travel_minutes(
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float,
    user_lng: float,
    speed_kmh: float | None = None,
) -> tuple[float, int]:
    """Return (distance_km, travel_minutes) using configurable urban scooter speed."""
    speed = speed_kmh if speed_kmh and speed_kmh > 0 else settings.average_delivery_speed_kmh
    distance_km = haversine_km(restaurant_lat, restaurant_lng, user_lat, user_lng)
    raw_minutes = (distance_km / speed) * 60.0 + settings.base_pickup_buffer_minutes
    travel_minutes = max(3, int(math.ceil(raw_minutes)))
    return round(distance_km, 2), travel_minutes


def calculate_delivery_eta(
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float,
    user_lng: float,
) -> dict:
    distance_km, travel_minutes = calculate_travel_minutes(
        restaurant_lat, restaurant_lng, user_lat, user_lng
    )
    return {
        "distance_km": distance_km,
        "travel_minutes": travel_minutes,
        "prep_minutes": int(prep_minutes),
        "delivery_eta_minutes": int(prep_minutes) + travel_minutes,
        "speed_assumption_kmh": settings.average_delivery_speed_kmh,
    }
