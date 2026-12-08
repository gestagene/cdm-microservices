import uuid, jwt
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.core.config import settings
from src.chat.exceptions import InvalidTokenError, TokenExpiredError, ForbiddenError

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    id_verified: bool
    username: str

def authenticate_token(token: str) -> tuple[CurrentUser, int]:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={"require": ["exp", "sub"]},
        )

        user = CurrentUser(
            id=uuid.UUID(payload["sub"]),
            id_verified=bool(payload.get("id_verified", False)),
            username=str(payload.get("username", ""))
        )

        return user, int(payload["exp"])
    
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError() from exc
    
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise InvalidTokenError() from exc
    
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> CurrentUser:
    if credentials is None:
        raise InvalidTokenError()
    
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.secret_key, 
            algorithms=[settings.algorithm],
        )
        return CurrentUser(
            id=uuid.UUID(payload["sub"]),
            id_verified=bool(payload.get("id_verified", False)),
            username=str(payload.get("username", ""))
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise InvalidTokenError() from exc

async def require_verified(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.id_verified:
        raise ForbiddenError("Verify your student ID first")
    return user