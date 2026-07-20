#!/usr/bin/env python3
"""
⌨️ Конструкторы inline-клавиатур Amora.
Только официальный InlineKeyboardButton/InlineKeyboardMarkup из Bot API.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from config import (
    E_ARROW_L, E_ARROW_R, E_BACK, E_BOOST, E_CHAT, E_EYES, E_FEMALE,
    E_GEAR, E_GIFT, E_HEART, E_MALE, E_NO, E_OK, E_PHOTO, E_REPORT,
    E_STAR, E_TRASH,
)


def main_menu_kb(likes_count: int = 0) -> InlineKeyboardMarkup:
    likes_badge = f" ({likes_count})" if likes_count else ""
    rows = [
        [InlineKeyboardButton(f"{E_HEART} Смотреть анкеты", callback_data="menu:browse")],
        [
            InlineKeyboardButton(f"{E_EYES} Кто меня лайкнул{likes_badge}", callback_data="menu:liked_me"),
            InlineKeyboardButton("💞 Мои мэтчи", callback_data="menu:matches"),
        ],
        [
            InlineKeyboardButton("👤 Моя анкета", callback_data="menu:my_profile"),
            InlineKeyboardButton(f"{E_BOOST} Поднять анкету", callback_data="menu:boost"),
        ],
        [
            InlineKeyboardButton(f"{E_GIFT} Пригласить друга", callback_data="menu:referral"),
            InlineKeyboardButton(f"{E_GEAR} Настройки", callback_data="menu:settings"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def gender_kb(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"{E_MALE} Парень", callback_data=f"{prefix}:male"),
            InlineKeyboardButton(f"{E_FEMALE} Девушка", callback_data=f"{prefix}:female"),
        ],
    ])


def looking_for_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"{E_MALE} Парней", callback_data="lookfor:male"),
            InlineKeyboardButton(f"{E_FEMALE} Девушек", callback_data="lookfor:female"),
        ],
        [InlineKeyboardButton("🌈 Всех", callback_data="lookfor:any")],
    ])


def photos_done_kb(count: int) -> InlineKeyboardMarkup:
    rows = []
    if count > 0:
        rows.append([InlineKeyboardButton(f"{E_OK} Готово ({count}/5)", callback_data="photos:done")])
    return InlineKeyboardMarkup(rows) if rows else InlineKeyboardMarkup([[]])


def browse_kb(target_id: int, photo_idx: int, photo_total: int) -> InlineKeyboardMarkup:
    nav_row = []
    if photo_total > 1:
        nav_row = [
            InlineKeyboardButton(E_ARROW_L, callback_data=f"nav:{target_id}:{photo_idx - 1}"),
            InlineKeyboardButton(f"{photo_idx + 1}/{photo_total}", callback_data="noop"),
            InlineKeyboardButton(E_ARROW_R, callback_data=f"nav:{target_id}:{photo_idx + 1}"),
        ]
    rows = []
    if nav_row:
        rows.append(nav_row)
    rows.append([
        InlineKeyboardButton(f"{E_NO}", callback_data=f"pass:{target_id}"),
        InlineKeyboardButton("⭐️", callback_data=f"super:{target_id}"),
        InlineKeyboardButton(f"{E_HEART}", callback_data=f"like:{target_id}"),
    ])
    rows.append([
        InlineKeyboardButton(f"{E_REPORT} Жалоба", callback_data=f"report:{target_id}"),
        InlineKeyboardButton("🔒 Блок", callback_data=f"block:{target_id}"),
    ])
    rows.append([InlineKeyboardButton(f"{E_BACK} В меню", callback_data="menu:root")])
    return InlineKeyboardMarkup(rows)


def match_kb(other_id: int, other_username: str | None) -> InlineKeyboardMarkup:
    if other_username:
        url = f"https://t.me/{other_username}"
    else:
        url = f"tg://user?id={other_id}"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"{E_CHAT} Написать", url=url)],
        [InlineKeyboardButton(f"{E_BACK} В меню", callback_data="menu:root")],
    ])


def liked_me_kb(candidates: list[int]) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"{E_HEART} Смотреть по одной", callback_data="menu:browse_likes")]]
    rows.append([InlineKeyboardButton(f"{E_BACK} В меню", callback_data="menu:root")])
    return InlineKeyboardMarkup(rows)


def back_kb(target: str = "menu:root") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(f"{E_BACK} В меню", callback_data=target)]])


def settings_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Заполнить анкету заново", callback_data="settings:redo")],
        [InlineKeyboardButton(f"{E_PHOTO} Обновить фото", callback_data="settings:photos")],
        [InlineKeyboardButton(f"{E_TRASH} Удалить анкету", callback_data="settings:delete")],
        [InlineKeyboardButton(f"{E_BACK} В меню", callback_data="menu:root")],
    ])


def confirm_delete_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(f"{E_OK} Да, удалить", callback_data="settings:delete_confirm"),
            InlineKeyboardButton(f"{E_NO} Отмена", callback_data="menu:settings"),
        ],
    ])


def report_reason_kb(target_id: int) -> InlineKeyboardMarkup:
    reasons = [
        ("Спам/реклама", "spam"),
        ("Фейк/чужие фото", "fake"),
        ("Оскорбления", "abuse"),
        ("Другое", "other"),
    ]
    rows = [[InlineKeyboardButton(label, callback_data=f"reportreason:{target_id}:{code}")]
            for label, code in reasons]
    rows.append([InlineKeyboardButton(f"{E_BACK} Отмена", callback_data="menu:browse")])
    return InlineKeyboardMarkup(rows)
