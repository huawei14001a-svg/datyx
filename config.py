#!/usr/bin/env python3
"""
💘 Amora — Telegram Dating Bot
Конфигурация: токены, константы, эмодзи.
Deploy: Railway.app | Переменная окружения BOT_TOKEN обязательна.
"""

import os

# ══════════════════════════════════════════════════════
#                       ENV / CONFIG
# ══════════════════════════════════════════════════════

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
DB_PATH: str = os.getenv("DB_PATH", "amora.db")
ADMIN_IDS: list[int] = [
    int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
]

# ── Лимиты и экономика вовлечённости ──────────────────
FREE_DAILY_VIEWS       = 15     # анкет в день без бонусов
REFERRAL_BONUS_VIEWS   = 10     # доп. просмотров за 1 приглашённого друга
DAILY_SUPERLIKE_FREE   = 1      # суперлайков в день бесплатно
BOOST_DURATION_MIN     = 30     # минут действия поднятия анкеты
REPORT_AUTOBAN_COUNT   = 5      # жалоб для авто-скрытия анкеты
MIN_AGE, MAX_AGE       = 18, 90
MAX_PHOTOS             = 5
MIN_BIO_LEN, MAX_BIO_LEN = 5, 500
MAX_NAME_LEN           = 30

# ── Telegram message effects (только личные чаты) ─────
# Официальные встроенные ID эффектов Bot API (message_effect_id).
EFFECT_FIRE     = "5104841245755180586"
EFFECT_HEART    = "5044134455711629726"
EFFECT_CONFETTI = "5046507253588062484"
EFFECT_THUMBSUP = "5107584321108051014"
EFFECT_STAR     = "5104858069535582021"

# ══════════════════════════════════════════════════════
#                       EMOJI / СТИЛЬ
# ══════════════════════════════════════════════════════

E_HEART   = "💘"
E_FIRE    = "🔥"
E_STAR    = "⭐️"
E_SPARK   = "✨"
E_OK      = "✅"
E_NO      = "❌"
E_WARN    = "⚠️"
E_LOCK    = "🔒"
E_UNLOCK  = "🔓"
E_BOOST   = "🚀"
E_EYES    = "👀"
E_GIFT    = "🎁"
E_CHAT    = "💬"
E_GEAR    = "⚙️"
E_BACK    = "🔙"
E_MALE    = "🚹"
E_FEMALE  = "🚺"
E_PIN     = "📍"
E_CAKE    = "🎂"
E_PHOTO   = "🖼"
E_TRASH   = "🗑"
E_CROWN   = "👑"
E_RING    = "💍"
E_SHIELD  = "🛡"
E_BELL    = "🔔"
E_MUTE    = "🔕"
E_ARROW_L = "◀️"
E_ARROW_R = "▶️"
E_REPORT  = "🚩"

GENDER_LABEL = {"male": f"{E_MALE} Парень", "female": f"{E_FEMALE} Девушка"}
LOOKING_LABEL = {
    "male": f"{E_MALE} Парней",
    "female": f"{E_FEMALE} Девушек",
    "any": "🌈 Всех",
}
