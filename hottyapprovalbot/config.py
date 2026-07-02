"""
Central configuration for GK GS QUIZ BOT (@HottyApprovalBot).
All environment-dependent values are loaded here so the rest of the
codebase never touches os.environ directly.
"""

import os
import sys
import logging
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "8883025490:AAGsARj7hr4a_Uhd37Af7Tzlr76UyaPurgk")
OWNER_ID = int(os.getenv("OWNER_ID", "8576582616"))

FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "./firebase-credentials.json")
FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL", "https://telegrambotproject-aae10-default-rtdb.asia-southeast1.firebasedatabase.app")

GROUP_LINK = os.getenv("GROUP_LINK", "https://t.me/UpscSscBpscGkGsQuizGrp")
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/Styx_Enforcer")
SUPPORT_LINK = os.getenv("SUPPORT_LINK", "https://t.me/UpscSscBpscGkGsQuizGrp")

# Firebase DB node paths (single source of truth for keys used across the app)
NODE_BLACKLIST = "blacklist"
NODE_AUTHORIZED = "authorized_users"
NODE_PENDING = "pending_requests"
NODE_SETTINGS = "settings"

BOT_NAME = "GK GS QUIZ BOT"

RULES_TEXT = (
    "COMMUNITY RULES\n"
    "1. Maintain Academic Discipline: Keep discussions strictly relevant.\n"
    "2. Zero Tolerance for Spam: Unsolicited links or ads result in immediate ban.\n"
    "3. Respect: All members must be treated with professional courtesy.\n"
    "4. Updates: Mandatory monitoring of @Styx_Enforcer for administrative news."
)


def validate_config() -> None:
    """Fail fast and loudly if required configuration is missing."""
    missing = []
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not FIREBASE_DB_URL:
        missing.append("FIREBASE_DB_URL")
    if not os.path.exists(FIREBASE_CREDENTIALS_PATH):
        missing.append(f"FIREBASE_CREDENTIALS_PATH (file not found: {FIREBASE_CREDENTIALS_PATH})")

    if missing:
        logging.critical(
            "Missing required configuration: %s. Copy .env.example to .env and fill it in.",
            ", ".join(missing),
        )
        sys.exit(1)


def setup_logging() -> None:
    """Rotating file logging + console logging, kept small for Termux storage limits."""
    from logging.handlers import RotatingFileHandler

    os.makedirs("logs", exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    file_handler = RotatingFileHandler(
        "logs/bot.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    root.addHandler(console_handler)

    # Quiet down noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
