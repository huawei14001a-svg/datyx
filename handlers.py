#!/usr/bin/env python3
"""
🕹️ Основная логика Amora: меню, карусель показов, лайки/мэтчи,
настройки, реферальная система, жалобы/блокировки, админ-панель.
"""

import time

from telegram import InputMediaPhoto, Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import CommandHandler, CallbackQueryHandler, ContextTypes

import db
import texts
from config import (
    ADMIN_IDS, BOOST_DURATION_MIN, EFFECT_CONFETTI, FREE_DAILY_VIEWS,
)
from keyboards import (
    back_kb, browse_kb, confirm_delete_kb, liked_me_kb, main_menu_kb,
    match_kb, report_reason_kb, settings_kb,
)


# ══════════════════════════════════════════════════════
#                   ВСПОМОГАТЕЛЬНОЕ
# ══════════════════════════════════════════════════════

def compatibility_score(a: dict, b: dict) -> int:
    """Лёгкая эвристика «совместимости» — фирменная фишка бота."""
    score = 60
    if a.get("city") and b.get("city") and a["city"].strip().lower() == b["city"].strip().lower():
        score += 20
    age_gap = abs((a.get("age") or 0) - (b.get("age") or 0))
    score += max(0, 15 - age_gap * 2)
    score = max(40, min(99, score))
    return score


async def _reset_daily_if_needed(user: dict) -> dict:
    now = int(time.time())
    if now - (user.get("daily_reset_at") or 0) > 86400:
        await db.update_user(user["user_id"], daily_views_used=0, daily_superlike_used=0, daily_reset_at=now)
        user["daily_views_used"] = 0
        user["daily_superlike_used"] = 0
    return user


def _views_left(user: dict) -> int:
    used = user.get("daily_views_used") or 0
    bonus = user.get("bonus_views") or 0
    return FREE_DAILY_VIEWS + bonus - used


async def send_profile_card(chat_send, viewer_id: int, candidate: dict, photo_idx: int = 0):
    """Отправляет новую карточку анкеты (используется при первом показе)."""
    photos = await db.get_photos(candidate["user_id"])
    if not photos:
        return None
    photo_idx = max(0, min(photo_idx, len(photos) - 1))
    viewer = await db.get_user(viewer_id)
    compat = compatibility_score(viewer or {}, candidate)
    caption = texts.profile_caption(candidate, photo_idx, len(photos), compat)
    kb = browse_kb(candidate["user_id"], photo_idx, len(photos))
    msg = await chat_send(
        photo=photos[photo_idx],
        caption=caption,
        parse_mode=ParseMode.HTML,
        reply_markup=kb,
        protect_content=True,  # анти-скриншот-спам чужих анкет
    )
    return msg


# ══════════════════════════════════════════════════════
#                       /start
# ══════════════════════════════════════════════════════

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_chat.type != "private":
        await update.message.reply_text(texts.NOT_PRIVATE)
        return

    user = update.effective_user
    referred_by = None
    if context.args and context.args[0].isdigit():
        ref_id = int(context.args[0])
        if ref_id != user.id:
            referred_by = ref_id

    await db.ensure_user(user.id, user.username, referred_by=referred_by)
    profile = await db.get_user(user.id)

    if profile and profile["is_active"]:
        likes_n = await db.count_likes_received(user.id)
        await update.message.reply_text(
            texts.MAIN_MENU_CAPTION, parse_mode=ParseMode.HTML,
            reply_markup=main_menu_kb(likes_n),
        )
    else:
        from keyboards import InlineKeyboardButton, InlineKeyboardMarkup
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("💘 Создать анкету", callback_data="menu:create_profile")]])
        await update.message.reply_text(texts.WELCOME, parse_mode=ParseMode.HTML, reply_markup=kb)


# ══════════════════════════════════════════════════════
#                     ГЛАВНОЕ МЕНЮ
# ══════════════════════════════════════════════════════

async def on_menu_root(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    likes_n = await db.count_likes_received(q.from_user.id)
    await q.edit_message_caption(
        caption=texts.MAIN_MENU_CAPTION, parse_mode=ParseMode.HTML, reply_markup=main_menu_kb(likes_n),
    ) if q.message.photo else await q.edit_message_text(
        texts.MAIN_MENU_CAPTION, parse_mode=ParseMode.HTML, reply_markup=main_menu_kb(likes_n),
    )


async def on_menu_my_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    profile = await db.get_user(q.from_user.id)
    if not profile or not profile["is_active"]:
        await q.message.reply_text(texts.NO_PROFILE)
        return
    photos = await db.get_photos(profile["user_id"])
    caption = texts.profile_caption(profile, 0, len(photos))
    if photos:
        await q.message.reply_photo(photos[0], caption=caption, parse_mode=ParseMode.HTML,
                                     reply_markup=settings_kb())
    else:
        await q.message.reply_text(caption, parse_mode=ParseMode.HTML, reply_markup=settings_kb())


# ══════════════════════════════════════════════════════
#                  КАРУСЕЛЬ ПОКАЗОВ
# ══════════════════════════════════════════════════════

async def on_menu_browse(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    await _show_next(update, context, via_edit=False)


async def _show_next(update: Update, context: ContextTypes.DEFAULT_TYPE, via_edit: bool) -> None:
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not user or not user["is_active"]:
        await context.bot.send_message(user_id, texts.NO_PROFILE)
        return
    user = await _reset_daily_if_needed(user)
    if _views_left(user) <= 0:
        await context.bot.send_message(user_id, texts.DAILY_LIMIT_REACHED, reply_markup=back_kb())
        return

    candidate = await db.next_candidate(user_id)
    if not candidate:
        await context.bot.send_message(user_id, texts.NO_MORE_CANDIDATES, reply_markup=back_kb())
        return

    await db.update_user(user_id, daily_views_used=(user.get("daily_views_used") or 0) + 1)
    await send_profile_card(
        lambda **kw: context.bot.send_photo(chat_id=user_id, **kw), user_id, candidate, 0,
    )


async def on_carousel_nav(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Переключение фото внутри карточки анкеты — edit_message_media (карусель)."""
    q = update.callback_query
    _, target_id_s, idx_s = q.data.split(":")
    target_id, idx = int(target_id_s), int(idx_s)

    candidate = await db.get_user(target_id)
    if not candidate:
        await q.answer("Анкета больше не доступна", show_alert=True)
        return
    photos = await db.get_photos(target_id)
    if not photos:
        await q.answer()
        return
    idx = idx % len(photos)  # закольцованная карусель

    viewer = await db.get_user(q.from_user.id)
    compat = compatibility_score(viewer or {}, candidate)
    caption = texts.profile_caption(candidate, idx, len(photos), compat)
    kb = browse_kb(target_id, idx, len(photos))
    try:
        await q.edit_message_media(
            media=InputMediaPhoto(photos[idx], caption=caption, parse_mode=ParseMode.HTML),
            reply_markup=kb,
        )
        await q.answer()
    except TelegramError:
        await q.answer()


async def on_noop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()


async def on_pass(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    target_id = int(q.data.split(":")[1])
    await db.record_pass(q.from_user.id, target_id)
    await q.answer("Пропущено")
    await q.message.delete()
    await _show_next(update, context, via_edit=False)


async def on_like(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_like(update, context, is_super=False)


async def on_super(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await db.get_user(update.effective_user.id)
    user = await _reset_daily_if_needed(user)
    if (user.get("daily_superlike_used") or 0) >= 1:
        await update.callback_query.answer("⭐️ Суперлайк уже использован сегодня", show_alert=True)
        return
    await db.update_user(user["user_id"], daily_superlike_used=(user.get("daily_superlike_used") or 0) + 1)
    await _handle_like(update, context, is_super=True)


async def _handle_like(update: Update, context: ContextTypes.DEFAULT_TYPE, is_super: bool) -> None:
    q = update.callback_query
    target_id = int(q.data.split(":")[1])
    is_match = await db.record_like(q.from_user.id, target_id, is_super=is_super)
    await q.answer("⭐️ Суперлайк отправлен!" if is_super else "💘 Лайк отправлен!")
    await q.message.delete()

    if is_match:
        await _announce_match(context, q.from_user.id, target_id)

    await _show_next(update, context, via_edit=False)


async def _announce_match(context: ContextTypes.DEFAULT_TYPE, user1: int, user2: int) -> None:
    u1 = await db.get_user(user1)
    u2 = await db.get_user(user2)
    for me, other in ((u1, u2), (u2, u1)):
        photos = await db.get_photos(other["user_id"])
        caption = f"{texts.MATCH_TITLE}\n\nТы понравился(-ась) <b>{other.get('name','')}</b> — и наоборот!"
        kb = match_kb(other["user_id"], other.get("username"))
        try:
            if photos:
                await context.bot.send_photo(
                    chat_id=me["user_id"], photo=photos[0], caption=caption,
                    parse_mode=ParseMode.HTML, reply_markup=kb, message_effect_id=EFFECT_CONFETTI,
                )
            else:
                await context.bot.send_message(
                    chat_id=me["user_id"], text=caption, parse_mode=ParseMode.HTML,
                    reply_markup=kb, message_effect_id=EFFECT_CONFETTI,
                )
        except TelegramError:
            pass


# ══════════════════════════════════════════════════════
#                 КТО МЕНЯ ЛАЙКНУЛ
# ══════════════════════════════════════════════════════

async def on_menu_liked_me(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    likers = await db.who_liked_me(q.from_user.id, limit=50)
    if not likers:
        await q.message.reply_text("Пока никто не лайкнул — но всё впереди 👀", reply_markup=back_kb())
        return
    context.user_data["liked_me_queue"] = [u["user_id"] for u in likers]
    await q.message.reply_text(
        f"👀 Тебя лайкнули {len(likers)} человек! Смотри анкеты по одной и отвечай взаимностью.",
        reply_markup=liked_me_kb(context.user_data["liked_me_queue"]),
    )


async def on_menu_browse_likes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    queue = context.user_data.get("liked_me_queue") or []
    if not queue:
        await q.message.reply_text("Список закончился.", reply_markup=back_kb())
        return
    target_id = queue.pop(0)
    context.user_data["liked_me_queue"] = queue
    candidate = await db.get_user(target_id)
    if candidate:
        await send_profile_card(
            lambda **kw: context.bot.send_photo(chat_id=q.from_user.id, **kw), q.from_user.id, candidate, 0,
        )
    else:
        await on_menu_browse_likes(update, context)


# ══════════════════════════════════════════════════════
#                       МЭТЧИ
# ══════════════════════════════════════════════════════

async def on_menu_matches(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    matches = await db.get_matches(q.from_user.id)
    if not matches:
        await q.message.reply_text("Пока нет мэтчей — иди смотреть анкеты 💘", reply_markup=back_kb())
        return
    lines = ["💞 <b>Твои мэтчи:</b>\n"]
    for m in matches[:30]:
        lines.append(f"• {m.get('name','?')}, {m.get('age','?')} — {m.get('city','')}")
    await q.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML, reply_markup=back_kb())


# ══════════════════════════════════════════════════════
#                    BOOST / РЕФЕРАЛЫ
# ══════════════════════════════════════════════════════

async def on_menu_boost(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    until = int(time.time()) + BOOST_DURATION_MIN * 60
    await db.update_user(q.from_user.id, boost_until=until)
    await q.message.reply_text(
        f"🚀 Анкета поднята в топ показа на {BOOST_DURATION_MIN} минут!",
        reply_markup=back_kb(),
    )


async def on_menu_referral(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    me = await context.bot.get_me()
    link = f"https://t.me/{me.username}?start={q.from_user.id}"
    await q.message.reply_text(
        texts.REFERRAL_TEXT.format(link=link), parse_mode=ParseMode.HTML, reply_markup=back_kb(),
    )


# ══════════════════════════════════════════════════════
#                      НАСТРОЙКИ
# ══════════════════════════════════════════════════════

async def on_menu_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    profile = await db.get_user(q.from_user.id)
    if not profile or not profile["is_active"]:
        await q.message.reply_text(texts.NO_PROFILE)
        return
    await q.message.reply_text(texts.settings_caption(profile), parse_mode=ParseMode.HTML,
                                reply_markup=settings_kb())


async def on_settings_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    await q.edit_message_text("Удалить анкету без возможности восстановления?", reply_markup=confirm_delete_kb())


async def on_settings_delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    await db.delete_profile(q.from_user.id)
    await q.edit_message_text("🗑 Анкета удалена. Напиши /start, чтобы создать новую.")


# ══════════════════════════════════════════════════════
#                 ЖАЛОБЫ / БЛОКИРОВКИ
# ══════════════════════════════════════════════════════

async def on_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    target_id = int(q.data.split(":")[1])
    await q.answer()
    await q.message.reply_text("На что жалуемся?", reply_markup=report_reason_kb(target_id))


async def on_report_reason(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    _, target_id_s, reason = q.data.split(":")
    target_id = int(target_id_s)
    count = await db.report_user(q.from_user.id, target_id, reason)
    from config import REPORT_AUTOBAN_COUNT
    if count >= REPORT_AUTOBAN_COUNT:
        await db.update_user(target_id, is_hidden=1)
    await q.answer()
    await q.edit_message_text(texts.REPORT_THANKS)


async def on_block(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    target_id = int(q.data.split(":")[1])
    await db.block_user(q.from_user.id, target_id)
    await q.answer("Заблокировано")
    await q.edit_message_caption(caption=texts.BLOCKED_OK) if q.message.photo else await q.edit_message_text(texts.BLOCKED_OK)


# ══════════════════════════════════════════════════════
#                      АДМИН-ПАНЕЛЬ
# ══════════════════════════════════════════════════════

async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id not in ADMIN_IDS:
        return
    s = await db.stats()
    text = (
        "👑 <b>Amora — статистика</b>\n\n"
        f"Пользователей: <b>{s['total_users']}</b>\n"
        f"Активных анкет: <b>{s['active_profiles']}</b>\n"
        f"Лайков всего: <b>{s['likes']}</b>\n"
        f"Мэтчей: <b>{s['matches']}</b>\n"
        f"Забанено: <b>{s['banned']}</b>"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id not in ADMIN_IDS:
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Использование: /ban <user_id>")
        return
    target_id = int(context.args[0])
    await db.update_user(target_id, is_banned=1)
    await update.message.reply_text(f"🔨 Пользователь {target_id} забанен.")


async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user.id not in ADMIN_IDS:
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Использование: /unban <user_id>")
        return
    target_id = int(context.args[0])
    await db.update_user(target_id, is_banned=0, is_hidden=0)
    await update.message.reply_text(f"✅ Пользователь {target_id} разбанен.")


# ══════════════════════════════════════════════════════
#                 РЕГИСТРАЦИЯ ХЕНДЛЕРОВ
# ══════════════════════════════════════════════════════

def register_handlers(app) -> None:
    from telegram.ext import filters as _f

    app.add_handler(CommandHandler("start", cmd_start, filters=_f.ChatType.PRIVATE))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("ban", cmd_ban))
    app.add_handler(CommandHandler("unban", cmd_unban))

    app.add_handler(CallbackQueryHandler(on_menu_root, pattern="^menu:root$"))
    app.add_handler(CallbackQueryHandler(on_menu_my_profile, pattern="^menu:my_profile$"))
    app.add_handler(CallbackQueryHandler(on_menu_browse, pattern="^menu:browse$"))
    app.add_handler(CallbackQueryHandler(on_menu_liked_me, pattern="^menu:liked_me$"))
    app.add_handler(CallbackQueryHandler(on_menu_browse_likes, pattern="^menu:browse_likes$"))
    app.add_handler(CallbackQueryHandler(on_menu_matches, pattern="^menu:matches$"))
    app.add_handler(CallbackQueryHandler(on_menu_boost, pattern="^menu:boost$"))
    app.add_handler(CallbackQueryHandler(on_menu_referral, pattern="^menu:referral$"))
    app.add_handler(CallbackQueryHandler(on_menu_settings, pattern="^menu:settings$"))

    app.add_handler(CallbackQueryHandler(on_carousel_nav, pattern=r"^nav:"))
    app.add_handler(CallbackQueryHandler(on_noop, pattern="^noop$"))
    app.add_handler(CallbackQueryHandler(on_pass, pattern=r"^pass:"))
    app.add_handler(CallbackQueryHandler(on_super, pattern=r"^super:"))
    app.add_handler(CallbackQueryHandler(on_like, pattern=r"^like:"))

    app.add_handler(CallbackQueryHandler(on_report, pattern=r"^report:"))
    app.add_handler(CallbackQueryHandler(on_report_reason, pattern=r"^reportreason:"))
    app.add_handler(CallbackQueryHandler(on_block, pattern=r"^block:"))

    app.add_handler(CallbackQueryHandler(on_settings_delete, pattern="^settings:delete$"))
    app.add_handler(CallbackQueryHandler(on_settings_delete_confirm, pattern="^settings:delete_confirm$"))
