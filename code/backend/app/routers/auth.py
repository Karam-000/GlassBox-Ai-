# app/routers/auth.py
"""
Authentication endpoints — login, logout, profile, password change.
"""
import time
import logging
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from app.core.database import get_db
from app.core.config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from app.core.security import verify_password, get_password_hash, create_access_token
from app.models.user import User
from pydantic import BaseModel

router = APIRouter(tags=["Authentication"])
logger = logging.getLogger("auth")


# ── Schemas ─────────────────────────────────────

class ChangePassword(BaseModel):
    current_password: str
    new_password: str


# ── Auth Dependency ─────────────────────────────

async def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Validate user from HttpOnly cookie or Authorization header."""
    token_cookie = request.cookies.get("access_token")
    auth_header = request.headers.get("Authorization")

    token = None
    if token_cookie:
        token = token_cookie.replace("Bearer ", "")
    elif auth_header and auth_header.startswith("Bearer "):
        token = auth_header.replace("Bearer ", "")

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )

    if not token:
        raise credentials_exception

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    return user


async def get_current_admin(current_user: User = Depends(get_current_user)):
    """Ensure the user has admin role."""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return current_user


# ── Rate Limiting ───────────────────────────────

_LOGIN_WINDOW = 60
_LOGIN_MAX = 10
_login_events: dict[str, list[float]] = {}


def _check_rate_limit(ip: str) -> bool:
    """Simple in-memory rate limiter for login attempts."""
    now = time.time()
    if ip not in _login_events:
        _login_events[ip] = []
    _login_events[ip] = [t for t in _login_events[ip] if now - t < _LOGIN_WINDOW]
    if len(_login_events[ip]) >= _LOGIN_MAX:
        return False
    _login_events[ip].append(now)
    return True


# ── Routes ──────────────────────────────────────

@router.post("/auth/login")
def login(
    response: Response,
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Authenticate user and return JWT token."""
    client_ip = request.client.host
    if not _check_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")

    email = form_data.username.strip().lower() if form_data.username else ""
    user = db.query(User).filter(User.email == email).first()

    if not user or not user.is_active or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(data={"sub": user.email})

    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        secure=False,  # Set True in production HTTPS
        samesite="lax",
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )

    return {
        "status": "success",
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.post("/auth/logout")
def logout(response: Response):
    """Clear the auth cookie."""
    response.delete_cookie("access_token")
    return {"status": "success", "message": "Logged out"}


@router.get("/auth/me")
def me(current_user: User = Depends(get_current_user)):
    """Return current user profile."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
        "full_name": current_user.full_name,
        "contact_number": current_user.contact_number,
        "is_active": current_user.is_active,
    }


@router.post("/auth/change-password")
def change_password(
    payload: ChangePassword,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change password for the currently logged-in user."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password incorrect")
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password too short (min 8 chars)")

    current_user.hashed_password = get_password_hash(payload.new_password)
    db.add(current_user)
    db.commit()
    return {"status": "password_changed"}