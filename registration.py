#!/usr/bin/env python3
"""
📝 Мастер создания/редактирования анкеты — ConversationHandler.
Работает только в личных сообщениях.
"""

from telegram import ReplyKeyboardRemove, Update
from telegram.constants import ParseMode
from telegram.ext import (
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

import db
import texts
from config import MAX_NAME_LEN, MAX_PHOTOS, MAX_AGE, MIN_AGE, MIN_BIO_LEN, MAX_BIO_LEN
from keyboards import gender_kb, looking_for_kb, photos_done_kb, main_menu_kb

NAME, AGE, GENDER, LOOKING, CITY, BIO, PHOTOS = range(7)


async def start_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["reg"] = {"photos": []}
    target = update.message or update.callback_query.message
    await target.reply_text(texts.ASK_NAME, reply_markup=ReplyKeyboardRemove())
    return NAME


async def on_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    name = (update.message.text or "").strip()[:MAX_NAME_LEN]
    if not name:
        await update.message.reply_text(texts.ASK_NAME)
        return NAME
    context.user_data["reg"]["name"] = name
    await update.message.reply_text(texts.ASK_AGE)
    return AGE


async def on_age(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    raw = (update.message.text or "").strip()
    if not raw.isdigit() or not (MIN_AGE <= int(raw) <= MAX_AGE):
        await update.message.reply_text(texts.ASK_AGE_INVALID)
        return AGE
    context.user_data["reg"]["age"] = int(raw)
    await update.message.reply_text(texts.ASK_GENDER, reply_markup=gender_kb("gender"))
    return GENDER


async def on_gender(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    gender = q.data.split(":")[1]
    context.user_data["reg"]["gender"] = gender
    await q.edit_message_text(texts.ASK_LOOKING_FOR, reply_markup=looking_for_kb())
    return LOOKING


async def on_looking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    looking = q.data.split(":")[1]
    context.user_data["reg"]["looking_for"] = looking
    await q.edit_message_text(texts.ASK_CITY)
    return CITY


async def on_city(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    city = (update.message.text or "").strip()[:60]
    context.user_data["reg"]["city"] = city
    await update.message.reply_text(texts.ASK_BIO)
    return BIO


async def on_bio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    bio = (update.message.text or "").strip()
    if not (MIN_BIO_LEN <= len(bio) <= MAX_BIO_LEN):
        await update.message.reply_text(texts.ASK_BIO_INVALID)
        return BIO
    context.user_data["reg"]["bio"] = bio
    await update.message.reply_text(texts.ASK_PHOTOS)
    return PHOTOS


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    photos = context.user_data["reg"]["photos"]
    if len(photos) >= MAX_PHOTOS:
        await update.message.reply_text(texts.PHOTO_LIMIT, reply_markup=photos_done_kb(len(photos)))
        return PHOTOS
    file_id = update.message.photo[-1].file_id
    photos.append(file_id)
    await update.message.reply_text(
        texts.PHOTO_ADDED.format(n=len(photos)),
        reply_markup=photos_done_kb(len(photos)),
    )
    return PHOTOS


async def on_photos_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    photos = context.user_data.get("reg", {}).get("photos", [])
    if not photos:
        await q.message.reply_text(texts.NEED_ONE_PHOTO)
        return PHOTOS
    return await _save_profile(update, context)


async def _save_profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    reg = context.user_data["reg"]

    await db.clear_photos(user.id)
    await db.update_user(
        user.id,
        name=reg["name"],
        age=reg["age"],
        gender=reg["gender"],
        looking_for=reg["looking_for"],
        city=reg["city"],
        bio=reg["bio"],
        is_active=1,
        is_hidden=0,
    )
    for fid in reg["photos"]:
        await db.add_photo(user.id, fid)

    context.user_data.pop("reg", None)

    target = update.callback_query.message if update.callback_query else update.message
    await target.reply_text(texts.PROFILE_SAVED, parse_mode=ParseMode.HTML)
    likes_n = await db.count_likes_received(user.id)
    await target.reply_text(texts.MAIN_MENU_CAPTION, parse_mode=ParseMode.HTML,
                             reply_markup=main_menu_kb(likes_n))
    return ConversationHandler.END


async def cancel_registration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("reg", None)
    await update.message.reply_text("Отменено. Напиши /start, чтобы начать заново.")
    return ConversationHandler.END


def build_registration_conversation() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_registration, pattern="^menu:create_profile$"),
            CallbackQueryHandler(start_registration, pattern="^settings:redo$"),
        ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_name)],
            AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_age)],
            GENDER: [CallbackQueryHandler(on_gender, pattern="^gender:")],
            LOOKING: [CallbackQueryHandler(on_looking, pattern="^lookfor:")],
            CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_city)],
            BIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_bio)],
            PHOTOS: [
                MessageHandler(filters.PHOTO, on_photo),
                CallbackQueryHandler(on_photos_done, pattern="^photos:done$"),
            ],
        },
        fallbacks=[MessageHandler(filters.COMMAND & filters.Regex("^/cancel$"), cancel_registration)],
        name="registration",
        persistent=False,
    )
