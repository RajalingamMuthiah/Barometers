from datetime import datetime, timedelta, timezone
import hashlib

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from bson import ObjectId

from app.config import get_settings
from app.db import get_database
from app.models import TokenData


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return hash_password(plain_password) == hashed_password


def get_password_hash(password: str) -> str:
    return hash_password(password)


def create_access_token(data: dict) -> str:
    settings = get_settings()
    expire_at = datetime.now(timezone.utc) + timedelta(hours=12)
    payload = data.copy()
    payload["exp"] = expire_at
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> TokenData:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid token") from exc

    try:
        return TokenData.model_validate(payload)
    except Exception as exc:
        raise ValueError("Invalid token") from exc


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        token_data = decode_access_token(token)
    except ValueError as exc:
        raise unauthorized from exc

    expires_at = datetime.fromtimestamp(token_data.exp, tz=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise unauthorized

    try:
        user_object_id = ObjectId(token_data.user_id)
    except Exception as exc:
        raise unauthorized from exc

    database = get_database()
    user = await database["users"].find_one({"_id": user_object_id})
    if user is None:
        raise unauthorized

    return {
        "user_id": str(user["_id"]),
        "email": user.get("email", ""),
        "role": user.get("role", ""),
        "outlet_id": user.get("outlet_id", ""),
    }


def get_current_outlet(user: dict = Depends(get_current_user)) -> str:
    return user["outlet_id"]