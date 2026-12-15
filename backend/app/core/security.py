from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from passlib.context import CryptContext
from .config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(value: str) -> str:
    return pwd_context.hash(value)


def verify_password(value: str, hashed: str) -> bool:
    return pwd_context.verify(value, hashed)


def create_token(subject: str, audience: str, minutes: int | None = None) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes or settings.jwt_access_minutes)
    return jwt.encode({"sub": subject, "aud": audience, "exp": expire}, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str, audience: str) -> str:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"], audience=audience)["sub"]
    except (JWTError, KeyError) as exc:
        raise ValueError("invalid token") from exc

