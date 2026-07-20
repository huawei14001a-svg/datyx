#!/usr/bin/env python3
"""
✍️ Тексты и оформление сообщений Amora.
Единый визуальный стиль: HTML-разметка, эмодзи-акценты, чёткая структура.
"""

from config import E_CAKE, E_PIN, E_HEART, E_FIRE, E_STAR, GENDER_LABEL

WELCOME = (
    f"{E_HEART} <b>Amora — знакомства нового поколения</b>\n\n"
    "Здесь ты не просто листаешь анкеты — ты собираешь свою историю:\n"
    f"{E_FIRE} живая карусель фото вместо одной картинки\n"
    "👀 видишь, кто уже тебя лайкнул\n"
    "🚀 можешь поднять анкету в топ показа\n"
    "💞 умный процент совместимости\n\n"
    "Погнали создавать твою анкету — это займёт минуту."
)

NOT_PRIVATE = (
    f"{E_HEART} Я работаю только в личных сообщениях.\n"
    "Напиши мне в ЛС — там и знакомимся 😉"
)

ASK_NAME = "Как тебя зовут? Напиши имя, которое увидят другие."
ASK_AGE = f"{E_CAKE} Сколько тебе лет? (число от 18 до 90)"
ASK_AGE_INVALID = f"{E_CAKE} Введи возраст числом от 18 до 90."
ASK_GENDER = "Укажи свой пол:"
ASK_LOOKING_FOR = "Кого хочешь видеть в показах?"
ASK_CITY = f"{E_PIN} Из какого ты города?"
ASK_BIO = "Расскажи о себе в паре предложений — это первое, что читают люди."
ASK_BIO_INVALID = "Слишком коротко или слишком длинно. Напиши от 5 до 500 символов."
ASK_PHOTOS = (
    f"{E_FIRE} Пришли от 1 до 5 фото для карусели анкеты.\n"
    "Когда закончишь — нажми «Готово»."
)
PHOTO_ADDED = "Фото добавлено ({n}/5). Пришли ещё или нажми «Готово»."
PHOTO_LIMIT = "Максимум 5 фото. Нажми «Готово», чтобы продолжить."
NEED_ONE_PHOTO = "Нужно хотя бы одно фото, чтобы завершить анкету."

PROFILE_SAVED = (
    f"{E_HEART} <b>Анкета готова и уже в показах!</b>\n"
    "Ты можешь изменить её в любой момент через «⚙️ Настройки»."
)

NO_PROFILE = "У тебя ещё нет анкеты. Нажми «Создать анкету», чтобы начать."

MAIN_MENU_CAPTION = f"{E_HEART} <b>Главное меню Amora</b>\nВыбирай, что дальше:"

NO_MORE_CANDIDATES = (
    "🔭 Анкеты закончились — загляни чуть позже, база пополняется каждый день.\n"
    "А пока можешь поднять свою анкету 🚀, чтобы тебя увидели больше людей."
)

DAILY_LIMIT_REACHED = (
    "⏳ Дневной лимит просмотров исчерпан.\n"
    "Пригласи друга — получишь +10 просмотров, или возвращайся завтра."
)

MATCH_TITLE = f"{E_HEART}{E_HEART}{E_HEART} <b>Это мэтч!</b> {E_HEART}{E_HEART}{E_HEART}"

REPORT_THANKS = f"{E_STAR if False else '🚩'} Спасибо, жалоба отправлена модераторам."

BLOCKED_OK = "🔒 Пользователь заблокирован и больше не появится в твоих показах."

REFERRAL_TEXT = (
    "🎁 <b>Приглашай друзей — получай бонусы</b>\n\n"
    "За каждого друга, который запустит бота по твоей ссылке, "
    "ты получишь +10 дополнительных просмотров анкет.\n\n"
    "Твоя ссылка:\n<code>{link}</code>"
)


def profile_caption(u: dict, photo_idx: int, photo_total: int, compat: int | None = None) -> str:
    gender = GENDER_LABEL.get(u.get("gender"), "")
    lines = [f"<b>{u.get('name','')}, {u.get('age','')}</b>  {gender}"]
    if u.get("city"):
        lines.append(f"{E_PIN} {u['city']}")
    if compat is not None:
        lines.append(f"💞 Совместимость: <b>{compat}%</b>")
    if u.get("verified"):
        lines.append("🛡 Проверенная анкета")
    lines.append("")
    if u.get("bio"):
        lines.append(u["bio"])
    if photo_total > 1:
        lines.append(f"\n🖼 Фото {photo_idx + 1}/{photo_total}")
    return "\n".join(lines)


def settings_caption(u: dict) -> str:
    return (
        f"{u.get('name','—')}, {u.get('age','—')}\n"
        f"{GENDER_LABEL.get(u.get('gender'), '—')} · {u.get('city','—')}\n\n"
        f"{u.get('bio','')}"
    )
