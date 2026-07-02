"""
Thin async-friendly wrapper around Firebase Admin SDK's Realtime Database.
The firebase_admin SDK is synchronous under the hood, so all calls here are
run in a thread executor to avoid blocking the bot's asyncio event loop.
"""

import asyncio
import logging
import time
from typing import Optional

import firebase_admin
from firebase_admin import credentials, db

import config

logger = logging.getLogger(__name__)

_app: Optional[firebase_admin.App] = None


def init_firebase() -> None:
    """Initialize the Firebase app once. Safe to call multiple times."""
    global _app
    if _app is not None:
        return
    try:
        cred = credentials.Certificate(config.FIREBASE_CREDENTIALS_PATH)
        _app = firebase_admin.initialize_app(cred, {"databaseURL": config.FIREBASE_DB_URL})
        logger.info("Firebase initialized successfully.")
    except Exception:
        logger.exception("Failed to initialize Firebase.")
        raise


async def _run(fn, *args, **kwargs):
    """Run a blocking Firebase call off the event loop."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: fn(*args, **kwargs))


# ---------------------------------------------------------------------------
# Blacklist
# ---------------------------------------------------------------------------

async def is_blacklisted(user_id: int) -> bool:
    try:
        ref = db.reference(f"{config.NODE_BLACKLIST}/{user_id}")
        value = await _run(ref.get)
        return bool(value)
    except Exception:
        logger.exception("is_blacklisted lookup failed for user_id=%s", user_id)
        # Fail safe: if the DB is unreachable, do not silently authorize.
        raise


async def set_blacklisted(user_id: int, blacklisted: bool = True) -> None:
    ref = db.reference(f"{config.NODE_BLACKLIST}/{user_id}")
    await _run(ref.set, blacklisted)


# ---------------------------------------------------------------------------
# Authorized users
# ---------------------------------------------------------------------------

async def add_authorized_user(user_id: int, username: str, chat_id: int) -> None:
    ref = db.reference(f"{config.NODE_AUTHORIZED}/{user_id}")
    await _run(
        ref.set,
        {
            "username": username or "",
            "chat_id": chat_id,
            "authorized_at": int(time.time()),
        },
    )
    # Atomic-ish cleanup: remove from pending once authorized.
    await remove_pending_request(user_id)


async def count_authorized_users() -> int:
    ref = db.reference(config.NODE_AUTHORIZED)
    data = await _run(ref.get)
    return len(data) if data else 0


# ---------------------------------------------------------------------------
# Pending requests
# ---------------------------------------------------------------------------

async def add_pending_request(user_id: int, chat_id: int, username: str) -> None:
    ref = db.reference(f"{config.NODE_PENDING}/{user_id}")
    await _run(
        ref.set,
        {
            "chat_id": chat_id,
            "username": username or "",
            "requested_at": int(time.time()),
        },
    )


async def remove_pending_request(user_id: int) -> None:
    ref = db.reference(f"{config.NODE_PENDING}/{user_id}")
    await _run(ref.delete)


async def count_pending_requests() -> int:
    ref = db.reference(config.NODE_PENDING)
    data = await _run(ref.get)
    return len(data) if data else 0


# ---------------------------------------------------------------------------
# Settings (auto-approve toggle, system status)
# ---------------------------------------------------------------------------

async def get_auto_approve() -> bool:
    ref = db.reference(f"{config.NODE_SETTINGS}/auto_approve")
    value = await _run(ref.get)
    return bool(value) if value is not None else False


async def toggle_auto_approve() -> bool:
    """Flip the auto-approve flag atomically using a Firebase transaction."""
    ref = db.reference(f"{config.NODE_SETTINGS}/auto_approve")

    def _txn(current):
        return not bool(current)

    def _do_transaction():
        return ref.transaction(_txn)

    new_value = await _run(_do_transaction)
    return bool(new_value)


async def get_system_status() -> str:
    ref = db.reference(f"{config.NODE_SETTINGS}/status")
    value = await _run(ref.get)
    return value or "Online"


async def set_system_status(status: str) -> None:
    ref = db.reference(f"{config.NODE_SETTINGS}/status")
    await _run(ref.set, status)


async def clear_logs() -> None:
    """Clears the pending_requests node. Authorized users and blacklist are preserved."""
    ref = db.reference(config.NODE_PENDING)
    await _run(ref.delete)
