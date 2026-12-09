import asyncio
import logging
import time
from dataclasses import dataclass

from firebase_admin import auth as firebase_auth

from src.account.exceptions import InvalidPhoneTokenError

log = logging.getLogger("uvicorn.error")


@dataclass(frozen=True)
class PhoneClaims:
    uid: str
    phone_number: str


async def verify_phone_token(id_token: str) -> PhoneClaims:
    try:
        decoded = await asyncio.to_thread(
            firebase_auth.verify_id_token, id_token, check_revoked=True
        )
    except Exception as exc:
        raise InvalidPhoneTokenError() from exc

    if decoded.get("firebase", {}).get("sign_in_provider") != "phone":
        raise InvalidPhoneTokenError()
    if time.time() - decoded["auth_time"] > 300:           # must be fresh
        raise InvalidPhoneTokenError()
    phone = decoded.get("phone_number")
    if not phone:
        raise InvalidPhoneTokenError()
    return PhoneClaims(uid=decoded["uid"], phone_number=phone)


async def delete_firebase_user(uid: str) -> None:
    try:
        await asyncio.to_thread(firebase_auth.delete_user, uid)
    except Exception:
        log.warning("could not delete firebase user %s", uid)    # best effort, never block signup