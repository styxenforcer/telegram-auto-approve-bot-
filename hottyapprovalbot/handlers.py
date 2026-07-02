"""
Handlers for GK GS QUIZ BOT (@HottyApprovalBot).

Flow:
  1. ChatJoinRequest -> DM the user a verification prompt.
  2. User taps "Verify Identity" -> check blacklist -> approve/decline join request.
  3. On approval -> send final confirmation DM with permanent community links.
  4. Owner-only /admin dashboard with live counts + quick actions.
"""

import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import Forbidden, TelegramError
from telegram.ext import ContextTypes

import config
import firebase_db
import keyboards

logger = logging.getLogger(__name__)

# In-memory flag (per-process) tracking whether the owner is mid-broadcast.
# This is intentionally simple: only the owner ID can ever set/read it,
# and it does not need to survive a restart.
_broadcast_state = {"awaiting": False}


def _is_owner(user_id: int) -> bool:
    return user_id == config.OWNER_ID


def _display_name(user) -> str:
    if user.username:
        return f"@{user.username}"
    return user.full_name or str(user.id)


# ---------------------------------------------------------------------------
# Stage 1 & 2: Join request received -> send verification DM
# ---------------------------------------------------------------------------

async def handle_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    request = update.chat_join_request
    user = request.from_user
    chat = request.chat

    logger.info("Join request received: user_id=%s chat_id=%s", user.id, chat.id)

    try:
        await firebase_db.add_pending_request(user.id, chat.id, _display_name(user))
    except Exception:
        logger.exception("Could not record pending request for user_id=%s", user.id)

    # Respect the auto-approve toggle if the owner has switched it on.
    try:
        if await firebase_db.get_auto_approve():
            await _approve_and_confirm(context, user, chat.id)
            return
    except Exception:
        logger.exception("Auto-approve check failed; falling back to manual verification.")

    text = (
        f"*{config.BOT_NAME} - ACCESS GATEWAY*\n\n"
        "Your request is pending. Verify identity to access the community."
    )

    try:
        await context.bot.send_message(
            chat_id=user.id,
            text=text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.verification_keyboard(),
        )
    except Forbidden:
        logger.warning(
            "Cannot DM user_id=%s (bot blocked or no shared chat). "
            "They must start the bot privately first.",
            user.id,
        )
    except TelegramError:
        logger.exception("Failed to send verification DM to user_id=%s", user.id)


# ---------------------------------------------------------------------------
# Stage 3: Verification button pressed
# ---------------------------------------------------------------------------

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    data = query.data
    user = query.from_user

    await query.answer()

    if data == "verify_user":
        await _process_verification(query, context, user)
    elif data == "show_rules":
        await query.edit_message_text(
            config.RULES_TEXT, reply_markup=keyboards.back_keyboard()
        )
    elif data == "back_to_verify":
        await query.edit_message_text(
            f"*{config.BOT_NAME} - ACCESS GATEWAY*\n\n"
            "Your request is pending. Verify identity to access the community.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.verification_keyboard(),
        )
    elif data.startswith("admin_"):
        await _handle_admin_callback(query, context, user, data)


async def _process_verification(query, context, user) -> None:
    try:
        blacklisted = await firebase_db.is_blacklisted(user.id)
    except Exception:
        await query.edit_message_text(
            "A system error occurred while verifying you. Please try again shortly."
        )
        return

    # Find which chat this pending request belongs to.
    pending_ref_chat_id = context.bot_data.get("pending_chats", {}).get(user.id)

    if blacklisted:
        if pending_ref_chat_id:
            try:
                await context.bot.decline_chat_join_request(
                    chat_id=pending_ref_chat_id, user_id=user.id
                )
            except TelegramError:
                logger.exception("Failed to decline join request for user_id=%s", user.id)
        await query.edit_message_text("Access Denied. You do not meet community standards.")
        return

    await _approve_and_confirm(context, user, pending_ref_chat_id, query=query)


async def _approve_and_confirm(context, user, chat_id, query=None) -> None:
    """Approves the join request (if chat_id known), logs it, and sends the
    final confirmation DM with permanent community links."""
    if chat_id is not None:
        try:
            await context.bot.approve_chat_join_request(chat_id=chat_id, user_id=user.id)
        except TelegramError:
            logger.exception(
                "Failed to approve join request for user_id=%s chat_id=%s", user.id, chat_id
            )

    try:
        await firebase_db.add_authorized_user(user.id, _display_name(user), chat_id or 0)
    except Exception:
        logger.exception("Failed to log authorized user_id=%s", user.id)

    confirmation_text = (
        "*Access Granted*\n\n"
        "You have been verified successfully. Use the links below to get started."
    )

    if query is not None:
        await query.edit_message_text(
            confirmation_text,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.final_confirmation_keyboard(),
        )
    else:
        try:
            await context.bot.send_message(
                chat_id=user.id,
                text=confirmation_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=keyboards.final_confirmation_keyboard(),
            )
        except TelegramError:
            logger.exception("Failed to send confirmation DM to user_id=%s", user.id)


# ---------------------------------------------------------------------------
# Track chat_id per pending user so verification callbacks know which chat
# to approve/decline against (ChatJoinRequest carries this info at request
# time but the callback query later does not).
# ---------------------------------------------------------------------------

async def track_pending_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    request = update.chat_join_request
    context.bot_data.setdefault("pending_chats", {})[request.from_user.id] = request.chat.id


# ---------------------------------------------------------------------------
# /rules command (public utility, mirrors the "View Rules" button)
# ---------------------------------------------------------------------------

async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(config.RULES_TEXT)


# ---------------------------------------------------------------------------
# Stage 4 area: /admin dashboard (owner only, hidden from everyone else)
# ---------------------------------------------------------------------------

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not _is_owner(user.id):
        # Silently ignore for non-owners: no hint that /admin even exists.
        return

    await update.message.reply_text(
        await _build_admin_dashboard_text(),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboards.admin_dashboard_keyboard(await firebase_db.get_auto_approve()),
    )


async def _build_admin_dashboard_text() -> str:
    authorized = await firebase_db.count_authorized_users()
    pending = await firebase_db.count_pending_requests()
    status = await firebase_db.get_system_status()

    return (
        f"*{config.BOT_NAME} - ADMIN DASHBOARD*\n\n"
        f"Total Authorized Users: `{authorized}`\n"
        f"Total Pending Requests: `{pending}`\n"
        f"System Status: `{status}`"
    )


async def _handle_admin_callback(query, context, user, data: str) -> None:
    if not _is_owner(user.id):
        await query.edit_message_text("Unauthorized.")
        return

    if data == "admin_refresh":
        await query.edit_message_text(
            await _build_admin_dashboard_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.admin_dashboard_keyboard(await firebase_db.get_auto_approve()),
        )

    elif data == "admin_toggle_auto":
        new_value = await firebase_db.toggle_auto_approve()
        logger.info("Owner toggled auto-approve to %s", new_value)
        await query.edit_message_text(
            await _build_admin_dashboard_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.admin_dashboard_keyboard(new_value),
        )

    elif data == "admin_broadcast":
        _broadcast_state["awaiting"] = True
        await query.edit_message_text(
            "Send the message you want to broadcast to all authorized users.\n"
            "Send it as your next message in this chat.",
            reply_markup=keyboards.broadcast_cancel_keyboard(),
        )

    elif data == "admin_broadcast_cancel":
        _broadcast_state["awaiting"] = False
        await query.edit_message_text(
            await _build_admin_dashboard_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.admin_dashboard_keyboard(await firebase_db.get_auto_approve()),
        )

    elif data == "admin_clear_logs":
        await firebase_db.clear_logs()
        logger.info("Owner cleared pending-request logs.")
        await query.edit_message_text(
            await _build_admin_dashboard_text(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=keyboards.admin_dashboard_keyboard(await firebase_db.get_auto_approve()),
        )


async def handle_owner_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Captures the next plain-text message from the owner when a broadcast
    is pending. Must be registered with a filter that excludes commands."""
    user = update.effective_user
    if not _is_owner(user.id) or not _broadcast_state["awaiting"]:
        return

    _broadcast_state["awaiting"] = False
    message_text = update.message.text

    from firebase_admin import db as fb_db  # local import to avoid unused import if firebase disabled
    import asyncio

    loop = asyncio.get_running_loop()
    ref = fb_db.reference(config.NODE_AUTHORIZED)
    data = await loop.run_in_executor(None, ref.get)

    if not data:
        await update.message.reply_text("No authorized users to broadcast to.")
        return

    sent, failed = 0, 0
    for user_id_str in data.keys():
        try:
            await context.bot.send_message(chat_id=int(user_id_str), text=message_text)
            sent += 1
        except TelegramError:
            failed += 1

    await update.message.reply_text(f"Broadcast complete. Sent: {sent}, Failed: {failed}.")
