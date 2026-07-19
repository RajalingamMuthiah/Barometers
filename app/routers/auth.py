from fastapi import APIRouter, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.auth import create_access_token, get_password_hash, verify_password
from app.db import get_database
from app.models import TokenResponse, UserLogin, UserSignup


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(payload: UserSignup) -> TokenResponse:
    database = get_database()
    users = database["users"]

    existing_user = await users.find_one({"email": payload.email})
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with that email already exists",
        )

    user_document = {
        "email": payload.email,
        "password_hash": get_password_hash(payload.password),
        "role": payload.role,
        "outlet_id": payload.outlet_id,
    }
    try:
        result = await users.insert_one(user_document)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with that email already exists",
        ) from exc

    access_token = create_access_token(
        {
            "user_id": str(result.inserted_id),
            "outlet_id": payload.outlet_id,
            "role": payload.role,
        }
    )
    return TokenResponse(access_token=access_token)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin) -> TokenResponse:
    database = get_database()
    user = await database["users"].find_one({"email": payload.email})

    if user is None or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        {
            "user_id": str(user["_id"]),
            "outlet_id": user["outlet_id"],
            "role": user["role"],
        }
    )
    return TokenResponse(access_token=access_token)