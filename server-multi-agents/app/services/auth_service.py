# Auth service for password hashing and JWT tokens.

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from app.db.models import User
from app.repositories.user_repository import UserRepository
from fastapi import HTTPException
from sqlalchemy.orm import Session

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))


def _jwt_secret() -> str:
    return os.getenv("JWT_SECRET_KEY", "dev-insecure-change-me-in-production")


def hash_password(password: str) -> str:
    # Hash a password using stdlib scrypt with a random 16-byte salt.
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    # Verify a plaintext password against a stored salt:digest scrypt hash.
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def create_access_token(user: User) -> str:
    # Create a signed JWT token identifying the authenticated user.
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)


class AuthService:
    def __init__(self, db: Session) -> None:
        self._users = UserRepository(db)

    def register(self, username: str, password: str) -> tuple[User, str]:
        if self._users.get_by_username(username) is not None:
            raise HTTPException(status_code=409, detail="Username is already taken")

        user = self._users.create(username=username, password_hash=hash_password(password))
        return user, create_access_token(user)

    def login(self, username: str, password: str) -> tuple[User, str]:
        user = self._users.get_by_username(username)
        if user is None or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid username or password")

        return user, create_access_token(user)

    def get_user_from_token(self, token: str) -> User:
        try:
            payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
            user_id = int(payload["sub"])
        except (jwt.PyJWTError, KeyError, ValueError) as error:
            raise HTTPException(status_code=401, detail="Invalid or expired token") from error

        user = self._users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=401, detail="User account no longer exists")
        return user
