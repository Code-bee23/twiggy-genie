from __future__ import annotations

import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_city_coords
from app.core.security import create_access_token, hash_password, verify_password
from app.models.cart import Cart
from app.models.user import User
from app.schemas.auth import EvalTokenRequest, LoginRequest, ProfileUpdateRequest, SignupRequest


def signup_user(db: Session, payload: SignupRequest) -> tuple[User, str]:
    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    default_lat, default_lng = get_city_coords(payload.city)
    user = User(
        id=f"U-{uuid.uuid4().hex[:12]}",
        name=payload.name.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        phone=payload.phone,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city.strip(),
        budget=payload.budget,
        delivery_address=payload.delivery_address or f"{payload.city.strip()} City Center",
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        preferences=payload.preferences or {},
        is_eval_user=False,
    )
    db.add(user)
    db.flush()
    db.add(Cart(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, email=user.email)
    return user, token


def login_user(db: Session, payload: LoginRequest) -> tuple[User, str]:
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user_id=user.id, email=user.email)
    return user, token


def create_eval_user_and_token(db: Session, payload: EvalTokenRequest) -> tuple[User, str]:
    """
    Create a brand-new isolated user profile on every call to POST /api/eval/token
    and return a signed bearer JWT bound to that user.
    """
    uid = f"EVAL-{uuid.uuid4().hex[:12]}"
    email = f"{uid.lower()}@eval.twiggy.local"
    lat, lng = get_city_coords(payload.city)
    random_pw = secrets.token_urlsafe(24)

    user = User(
        id=uid,
        name=f"Eval User ({payload.city})",
        email=email,
        password_hash=hash_password(random_pw),
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city.strip(),
        budget=payload.budget,
        delivery_address=f"Evaluation Address, {payload.city.strip()}",
        lat=lat,
        lng=lng,
        preferences={"eval": True},
        is_eval_user=True,
    )
    db.add(user)
    db.flush()
    db.add(Cart(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        extra_claims={"is_eval": True, "jti": uuid.uuid4().hex},
    )
    return user, token


def update_user_profile(db: Session, user: User, payload: ProfileUpdateRequest) -> User:
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.diet is not None:
        user.diet = payload.diet
    if payload.allergens is not None:
        user.allergens = payload.allergens
    if payload.city is not None:
        city_changed = payload.city.strip().lower() != (user.city or "").lower()
        user.city = payload.city.strip()
        if city_changed and payload.lat is None and payload.lng is None:
            lat, lng = get_city_coords(user.city)
            user.lat = lat
            user.lng = lng
    if "budget" in payload.model_fields_set:
        user.budget = payload.budget
    if payload.delivery_address is not None:
        user.delivery_address = payload.delivery_address
    if payload.lat is not None:
        user.lat = payload.lat
    if payload.lng is not None:
        user.lng = payload.lng
    if payload.preferences is not None:
        user.preferences = payload.preferences

    db.commit()
    db.refresh(user)
    return user
