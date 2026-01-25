from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt
from app.settings import settings

bearer = HTTPBearer(auto_error=False)


def create_jwt(sub: str) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_ttl_minutes)
    return jwt.encode(
        {"sub": sub, "iss": settings.jwt_issuer, "iat": int(now.timestamp()), "exp": int(exp.timestamp())},
        settings.jwt_secret,
        algorithm="HS256",
    )


def require_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    if not creds:
        raise HTTPException(status_code=401, detail="Missing auth")
    try:
        claims = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"], issuer=settings.jwt_issuer)
        return claims["sub"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")


def require_device(request: Request) -> str:
    # MVP: shared key. Upgrade later to per-device keys or HTTPS mTLS.
    if request.headers.get("x-device-key") != settings.device_api_key:
        raise HTTPException(status_code=401, detail="Invalid device key")
    device_id = request.headers.get("x-device-id")
    if not device_id:
        raise HTTPException(status_code=400, detail="Missing x-device-id")
    return device_id

from fastapi import Request

def require_user_sse(request: Request, creds: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    # 1) Normal Authorization header (curl, etc.)
    if creds:
        try:
            claims = jwt.decode(
                creds.credentials,
                settings.jwt_secret,
                algorithms=["HS256"],
                issuer=settings.jwt_issuer,
            )
            return claims["sub"]
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid token")

    # 2) Browser EventSource fallback: token in query param
    token = request.query_params.get("token")
    if not token:
        raise HTTPException(status_code=401, detail="Missing token")

    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
        )
        return claims["sub"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
