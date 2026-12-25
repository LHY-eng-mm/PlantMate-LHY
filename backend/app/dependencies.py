from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from .core.database import get_db
from .core.security import decode_token
from .models import User, AdminUser


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "缺少登录凭证")
    return authorization[7:]


def current_user(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User:
    try: user_id = int(decode_token(_bearer(authorization), "user"))
    except ValueError: raise HTTPException(401, "登录已失效")
    user = db.get(User, user_id)
    if not user or user.status != "active": raise HTTPException(403, "账号不可用")
    return user


def current_user_optional(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> User | None:
    try: user_id = int(decode_token(_bearer(authorization), "user"))
    except (ValueError, HTTPException): return None
    user = db.get(User, user_id)
    if not user or user.status != "active": return None
    return user


def current_admin(authorization: str | None = Header(None), db: Session = Depends(get_db)) -> AdminUser:
    try: admin_id = int(decode_token(_bearer(authorization), "admin"))
    except ValueError: raise HTTPException(401, "管理员登录已失效")
    admin = db.get(AdminUser, admin_id)
    if not admin or admin.status != "active": raise HTTPException(403, "管理员账号不可用")
    return admin
