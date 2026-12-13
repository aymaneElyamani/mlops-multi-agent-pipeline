# Auth routes for register, login, and getting the current user.

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import AuthCredentials, AuthTokenResponse, UserResponse
from app.db.models import User
from app.db.session import get_db
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthTokenResponse, status_code=201)
def register(payload: AuthCredentials, db: Session = Depends(get_db)) -> AuthTokenResponse:
    user, token = AuthService(db).register(payload.username, payload.password)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: AuthCredentials, db: Session = Depends(get_db)) -> AuthTokenResponse:
    user, token = AuthService(db).login(payload.username, payload.password)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
