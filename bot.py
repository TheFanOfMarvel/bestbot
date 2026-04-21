import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

import sheets
from config import BOT_TOKEN, ALLOWED_USERS

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Conversation states
CHOOSING_STATUS, ENTERING_COMMENT = range(2)

# Call result options shown to the operator
CALL_STATUSES = [
    ("✅ Bog'landik",          "Bog'landik"),
    ("📵 Topilmadi",           "Topilmadi"),
    ("🔄 Qayta qo'ng'iroq",   "Qayta qo'ng'iroq"),
    ("⏭ Keyinroq",            "Keyinroq"),
]


def _allowed(user_id: int) -> bool:
    return not ALLOWED_USERS or user_id in ALLOWED_USERS


# ── Commands ──────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Salom!\n\n"
        "/list — qo'ng'iroq ro'yxatini olish\n"
        "/cancel — jarayonni bekor qilish"
    )


async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _allowed(update.effective_user.id):
        return

    await update.message.reply_text("⏳ Ro'yxat yuklanmoqda...")

    try:
        members = sheets.get_call_list(10)
    except Exception as exc:
        logger.error("get_call_list failed: %s", exc)
        await update.message.reply_text("❌ Xatolik: ro'yxatni yuklab bo'lmadi.")
        return

    if not members:
        await update.message.reply_text(
            "✅ Bugun barcha a'zolarga qo'ng'iroq qilingan yoki ro'yxat bo'sh."
        )
        return

    for i, m in enumerate(members, 1):
        try:
            debt_val = int(float(m["debt"].replace(" ", "").replace(",", ".")))
            debt_str = f"{debt_val:,} so'm" if debt_val > 0 else "Yo'q"
        except (ValueError, AttributeError):
            debt_str = m["debt"] or "—"

        text = (
            f"*{i}. {m['name']}*\n"
            f"📞 `{m['phone']}`\n"
            f"📦 {m['paket']}  |  💰 Qarzdorlik: {debt_str}\n"
            f"📊 Status: {m['status']}"
        )
        keyboard = [[
            InlineKeyboardButton(
                "💬 Izoh qoldirish",
                callback_data=f"feedback:{m['row']}:{m['name']}",
            )
        ]]
        await update.message.reply_text(
            text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


# ── Conversation: feedback flow ───────────────────────────────────────────────

async def cb_feedback_start(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    query = update.callback_query
    await query.answer()

    if not _allowed(query.from_user.id):
        return ConversationHandler.END

    _, row, name = query.data.split(":", 2)
    context.user_data["row"] = int(row)
    context.user_data["member_name"] = name

    keyboard = [
        [InlineKeyboardButton(label, callback_data=f"status:{code}")]
        for label, code in CALL_STATUSES
    ]
    await query.message.reply_text(
        f"👤 *{name}*\n\nQo'ng'iroq natijasini tanlang:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
    return CHOOSING_STATUS


async def cb_status_chosen(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    query = update.callback_query
    await query.answer()

    status = query.data.split(":", 1)[1]
    context.user_data["call_status"] = status

    await query.edit_message_text(
        f"Holat: *{status}*\n\nIzohingizni yozing (yoki /cancel):",
        parse_mode="Markdown",
    )
    return ENTERING_COMMENT


async def msg_comment(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    comment = update.message.text.strip()
    row = context.user_data["row"]
    call_status = context.user_data["call_status"]
    member_name = context.user_data.get("member_name", "")
    operator = update.effective_user.full_name

    try:
        sheets.save_feedback(row, call_status, comment, operator)
        await update.message.reply_text(
            f"✅ Saqlandi!\n\n"
            f"👤 {member_name}\n"
            f"📊 Holat: {call_status}\n"
            f"💬 Izoh: {comment}\n"
            f"🧑‍💼 Operator: {operator}"
        )
    except Exception as exc:
        logger.error("save_feedback failed: %s", exc)
        await update.message.reply_text(
            "❌ Xatolik yuz berdi. Qayta urinib ko'ring."
        )

    context.user_data.clear()
    return ConversationHandler.END


async def cmd_cancel(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    context.user_data.clear()
    await update.message.reply_text("❌ Bekor qilindi.")
    return ConversationHandler.END


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    feedback_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(cb_feedback_start, pattern=r"^feedback:")
        ],
        states={
            CHOOSING_STATUS: [
                CallbackQueryHandler(cb_status_chosen, pattern=r"^status:")
            ],
            ENTERING_COMMENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, msg_comment)
            ],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        per_user=True,
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(feedback_conv)

    logger.info("Bot is running.")
    app.run_polling()


if __name__ == "__main__":
    main()
