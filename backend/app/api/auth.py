from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    SignupRequest,
    UserOut,
)
from app.services.auth_service import (
    create_eval_user_and_token,
    login_user,
    signup_user,
)

router = APIRouter(tags=["auth"])


@router.post("/api/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    user, token = signup_user(db, payload)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user, token = login_user(db, payload)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.post("/api/auth/logout")
def logout():
    # Stateless JWT logout; client discards the token.
    return {"ok": True, "message": "Logged out successfully."}


@router.get("/api/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/api/eval/token", response_model=EvalTokenResponse, status_code=status.HTTP_200_OK)
def eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    """
    Mandatory automated evaluation endpoint.
    Always creates a fresh isolated user with the requested profile and returns a valid bearer JWT.
    """
    _user, token = create_eval_user_and_token(db, payload)
    return EvalTokenResponse(token=token)
