"""Inline keyboard layouts used across the bot."""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

import config


def verification_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Verify Identity 🛡️", callback_data="verify_user")],
            [InlineKeyboardButton("View Rules 📜", callback_data="show_rules")],
        ]
    )


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ Back", callback_data="back_to_verify")]]
    )


def final_confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🚀 Join Group", url=config.GROUP_LINK)],
            [InlineKeyboardButton("📢 Channel Updates", url=config.CHANNEL_LINK)],
            [InlineKeyboardButton("💬 Official Support", url=config.SUPPORT_LINK)],
        ]
    )


def admin_dashboard_keyboard(auto_approve: bool) -> InlineKeyboardMarkup:
    toggle_label = "🟢 Auto-Approve: ON" if auto_approve else "🔴 Auto-Approve: OFF"
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(toggle_label, callback_data="admin_toggle_auto")],
            [InlineKeyboardButton("📣 Broadcast Message", callback_data="admin_broadcast")],
            [InlineKeyboardButton("🧹 Clear Logs", callback_data="admin_clear_logs")],
            [InlineKeyboardButton("🔄 Refresh", callback_data="admin_refresh")],
        ]
    )


def broadcast_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("✖️ Cancel", callback_data="admin_broadcast_cancel")]]
    )
