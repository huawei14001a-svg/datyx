#!/usr/bin/env python3
"""
💾 Слой базы данных для Amora Dating Bot.
SQLite через aiosqlite — лёгкая база, отлично живёт на Railway
(файл на persistent volume, либо просто в контейнере для MVP).
"""

import time
from typing import Optional

import aiosqlite

from config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id           INTEGER PRIMARY KEY,
    username          TEXT,
    name              TEXT,
    age               INTEGER,
    gender            TEXT,               -- 'male' | 'female'
    looking_for       TEXT,               -- 'male' | 'female' | 'any'
    city              TEXT,
    bio               TEXT,
    is_active         INTEGER DEFAULT 0,  -- анкета заполнена и включена в поиск
    is_banned         INTEGER DEFAULT 0,
    is_hidden         INTEGER DEFAULT 0,  -- временно скрыта (жалобы/сам скрыл)
    verified          INTEGER DEFAULT 0,
    daily_views_used  INTEGER DEFAULT 0,
    daily_reset_at    INTEGER DEFAULT 0,
    daily_superlike_used INTEGER DEFAULT 0,
    bonus_views       INTEGER DEFAULT 0,  -- накопленные бонусные просмотры
    boost_until       INTEGER DEFAULT 0,
    referred_by       INTEGER,
    referral_count    INTEGER DEFAULT 0,
    created_at        INTEGER,
    last_active       INTEGER
);

CREATE TABLE IF NOT EXISTS photos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER,
    file_id   TEXT,
    position  INTEGER,
    FOREIGN KEY(user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS likes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    from_id    INTEGER,
    to_id      INTEGER,
    is_super   INTEGER DEFAULT 0,
    created_at INTEGER,
    UNIQUE(from_id, to_id)
);

CREATE TABLE IF NOT EXISTS passes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    from_id    INTEGER,
    to_id      INTEGER,
    created_at INTEGER,
    UNIQUE(from_id, to_id)
);

CREATE TABLE IF NOT EXISTS matches (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user1_id   INTEGER,
    user2_id   INTEGER,
    created_at INTEGER
);

CREATE TABLE IF NOT EXISTS blocks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    blocker_id  INTEGER,
    blocked_id  INTEGER,
    created_at  INTEGER,
    UNIQUE(blocker_id, blocked_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER,
    target_id   INTEGER,
    reason      TEXT,
    created_at  INTEGER
);
"""


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(_SCHEMA)
        await db.commit()


# ══════════════════════════════════════════════════════
#                       USERS
# ══════════════════════════════════════════════════════

async def ensure_user(user_id: int, username: Optional[str], referred_by: Optional[int] = None) -> None:
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        if row is None:
            await db.execute(
                "INSERT INTO users (user_id, username, created_at, last_active, referred_by) "
                "VALUES (?,?,?,?,?)",
                (user_id, username, now, now, referred_by),
            )
            if referred_by:
                await db.execute(
                    "UPDATE users SET referral_count = referral_count + 1, "
                    "bonus_views = bonus_views + 10 WHERE user_id=?",
                    (referred_by,),
                )
            await db.commit()
        else:
            await db.execute(
                "UPDATE users SET username=?, last_active=? WHERE user_id=?",
                (username, now, user_id),
            )
            await db.commit()


async def get_user(user_id: int) -> Optional[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def update_user(user_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [user_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {cols} WHERE user_id=?", vals)
        await db.commit()


async def touch_last_active(user_id: int) -> None:
    await update_user(user_id, last_active=int(time.time()))


async def delete_profile(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM photos WHERE user_id=?", (user_id,))
        await db.execute(
            "UPDATE users SET is_active=0, name=NULL, age=NULL, gender=NULL, "
            "looking_for=NULL, city=NULL, bio=NULL WHERE user_id=?",
            (user_id,),
        )
        await db.commit()


# ══════════════════════════════════════════════════════
#                       PHOTOS
# ══════════════════════════════════════════════════════

async def add_photo(user_id: int, file_id: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COALESCE(MAX(position),-1) FROM photos WHERE user_id=?", (user_id,))
        (max_pos,) = await cur.fetchone()
        await db.execute(
            "INSERT INTO photos (user_id, file_id, position) VALUES (?,?,?)",
            (user_id, file_id, max_pos + 1),
        )
        await db.commit()
        return max_pos + 1


async def get_photos(user_id: int) -> list[str]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT file_id FROM photos WHERE user_id=? ORDER BY position", (user_id,)
        )
        rows = await cur.fetchall()
        return [r[0] for r in rows]


async def clear_photos(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM photos WHERE user_id=?", (user_id,))
        await db.commit()


# ══════════════════════════════════════════════════════
#                  DISCOVERY / BROWSING
# ══════════════════════════════════════════════════════

async def next_candidate(viewer_id: int) -> Optional[dict]:
    """Возвращает следующую подходящую анкету, которую viewer ещё не оценивал."""
    viewer = await get_user(viewer_id)
    if not viewer or not viewer["is_active"]:
        return None

    looking = viewer["looking_for"]
    gender_filter = ""
    params: list = [viewer_id, viewer_id, viewer_id]
    if looking in ("male", "female"):
        gender_filter = "AND u.gender = ?"
        params.append(looking)

    # Так же не показываем тех, кто не хочет видеть viewer'а (по полу интереса).
    query = f"""
        SELECT u.*, MAX(u.boost_until) as boost
        FROM users u
        WHERE u.user_id != ?
          AND u.is_active = 1
          AND u.is_banned = 0
          AND u.is_hidden = 0
          {gender_filter}
          AND (u.looking_for = 'any' OR u.looking_for = (
                SELECT gender FROM users WHERE user_id = ?
          ))
          AND u.user_id NOT IN (SELECT to_id FROM likes WHERE from_id = ?)
          AND u.user_id NOT IN (SELECT to_id FROM passes WHERE from_id = ?)
          AND u.user_id NOT IN (SELECT blocked_id FROM blocks WHERE blocker_id = ?)
          AND u.user_id NOT IN (SELECT blocker_id FROM blocks WHERE blocked_id = ?)
        GROUP BY u.user_id
        ORDER BY (u.boost_until > ?) DESC, u.last_active DESC
        LIMIT 1
    """
    params = [viewer_id, viewer_id] + params + [int(time.time())]
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(query, params)
        row = await cur.fetchone()
        return dict(row) if row else None


async def record_pass(from_id: int, to_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO passes (from_id, to_id, created_at) VALUES (?,?,?)",
            (from_id, to_id, int(time.time())),
        )
        await db.commit()


async def record_like(from_id: int, to_id: int, is_super: bool = False) -> bool:
    """Возвращает True, если это взаимный лайк (мэтч)."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO likes (from_id, to_id, is_super, created_at) VALUES (?,?,?,?)",
            (from_id, to_id, int(is_super), int(time.time())),
        )
        await db.commit()
        cur = await db.execute(
            "SELECT 1 FROM likes WHERE from_id=? AND to_id=?", (to_id, from_id)
        )
        mutual = await cur.fetchone()
        if mutual:
            await db.execute(
                "INSERT INTO matches (user1_id, user2_id, created_at) VALUES (?,?,?)",
                (from_id, to_id, int(time.time())),
            )
            await db.commit()
            return True
        return False


async def who_liked_me(user_id: int, limit: int = 20) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT u.*, l.is_super FROM likes l
            JOIN users u ON u.user_id = l.from_id
            WHERE l.to_id = ?
              AND l.from_id NOT IN (SELECT to_id FROM likes WHERE from_id = ?)
            ORDER BY l.created_at DESC
            LIMIT ?
            """,
            (user_id, user_id, limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def count_likes_received(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT COUNT(*) FROM likes WHERE to_id=?", (user_id,))
        (n,) = await cur.fetchone()
        return n


async def get_matches(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT u.*, m.created_at as matched_at FROM matches m
            JOIN users u ON u.user_id = (
                CASE WHEN m.user1_id = ? THEN m.user2_id ELSE m.user1_id END
            )
            WHERE m.user1_id = ? OR m.user2_id = ?
            ORDER BY m.created_at DESC
            """,
            (user_id, user_id, user_id),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


# ══════════════════════════════════════════════════════
#                  BLOCKS / REPORTS
# ══════════════════════════════════════════════════════

async def block_user(blocker_id: int, blocked_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO blocks (blocker_id, blocked_id, created_at) VALUES (?,?,?)",
            (blocker_id, blocked_id, int(time.time())),
        )
        await db.commit()


async def report_user(reporter_id: int, target_id: int, reason: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO reports (reporter_id, target_id, reason, created_at) VALUES (?,?,?,?)",
            (reporter_id, target_id, reason, int(time.time())),
        )
        await db.commit()
        cur = await db.execute("SELECT COUNT(*) FROM reports WHERE target_id=?", (target_id,))
        (n,) = await cur.fetchone()
        return n


# ══════════════════════════════════════════════════════
#                       ADMIN / STATS
# ══════════════════════════════════════════════════════

async def stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        out = {}
        cur = await db.execute("SELECT COUNT(*) FROM users")
        (out["total_users"],) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM users WHERE is_active=1")
        (out["active_profiles"],) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM matches")
        (out["matches"],) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM likes")
        (out["likes"],) = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM users WHERE is_banned=1")
        (out["banned"],) = await cur.fetchone()
        return out
