from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import aiosqlite

UTC = timezone.utc


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def init(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(
                '''
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS users (
                    tg_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    accepted_terms INTEGER NOT NULL DEFAULT 0,
                    is_admin INTEGER NOT NULL DEFAULT 0,
                    balance REAL NOT NULL DEFAULT 0,
                    search_active INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    source_chat_id INTEGER NOT NULL,
                    source_message_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scheduled_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    payload_json TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ui_state (
                    tg_id INTEGER PRIMARY KEY,
                    main_chat_id INTEGER,
                    main_message_id INTEGER,
                    action_seq INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS temp_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER NOT NULL,
                    chat_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    expire_on_action_seq INTEGER NOT NULL,
                    important INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS search_prefs (
                    tg_id INTEGER PRIMARY KEY,
                    risk_mode TEXT NOT NULL DEFAULT 'balanced',
                    target_profile TEXT NOT NULL DEFAULT 'x2.5-x4.0',
                    scan_window_sec INTEGER NOT NULL DEFAULT 30,
                    exchanges_mode TEXT NOT NULL DEFAULT 'top3',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_prefs (
                    tg_id INTEGER PRIMARY KEY,
                    display_currency TEXT NOT NULL DEFAULT 'USD',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER NOT NULL,
                    method TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    amount REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    crypto_asset TEXT,
                    crypto_invoice_id TEXT,
                    crypto_pay_url TEXT,
                    receipt_file_id TEXT,
                    reviewed_by INTEGER,
                    review_note TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tg_id INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS referrals (
                    inviter_tg_id INTEGER NOT NULL,
                    invitee_tg_id INTEGER NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS verification_status (
                    tg_id INTEGER PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'none',
                    method TEXT,
                    updated_at TEXT NOT NULL
                );
                '''
            )
            await db.commit()
        await self._ensure_default_settings()

    async def _ensure_default_settings(self) -> None:
        defaults = {
            'onboarding_delay_sec': '120',
            'search_alert_delay_sec': '90',
            'inactivity_delay_sec': '3600',
            'onboarding_template_id': '',
            'search_template_id': '',
            'inactivity_template_id': '',
            'support_username': '@your_support_handle',
            'cryptobot_token': '',
            'rules_link': 'https://example.com/rules',
            'maintenance_mode': '0',
            'registration_enabled': '1',
            'signal_mode': 'balanced',
            'verification_fee_usd': '150',
            'verification_referral_count': '3',
            'verification_referral_min_balance': '150',
            'withdraw_why_template_id': '',
            'inline_invite_text': '✅ Попробуй наш сервис бесплатно на 3 дня!\n🚀 Быстрое подключение\n🔒 Безопасный доступ',
            'inline_invite_title': 'Приглашение в Skadi',
            'inline_invite_description': 'Отправить приглашение другу',
            'inline_invite_button_text': '🎁 Бесплатный доступ',
            'inline_invite_button_url': '{ref_link}',
            'referrals_intro_before': 'Отправьте приглашения друзьям через кнопку ниже.',
            'referrals_intro_after': 'Отлично. Продолжайте приглашать друзей и проверяйте прогресс.',
        }
        async with aiosqlite.connect(self.db_path) as db:
            for key, value in defaults.items():
                await db.execute(
                    'INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)',
                    (key, value),
                )
            await db.commit()

    async def upsert_user(self, tg_id: int, username: str | None, first_name: str | None, is_admin: bool) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                '''
                INSERT INTO users(tg_id, username, first_name, is_admin, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    username=excluded.username,
                    first_name=excluded.first_name,
                    is_admin=MAX(users.is_admin, excluded.is_admin),
                    updated_at=excluded.updated_at
                ''',
                (tg_id, username, first_name, 1 if is_admin else 0, now, now),
            )
            await db.commit()

    async def touch_user(self, tg_id: int) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('UPDATE users SET updated_at=? WHERE tg_id=?', (now, tg_id))
            await db.commit()

    async def accept_terms(self, tg_id: int) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE users SET accepted_terms=1, updated_at=? WHERE tg_id=?',
                (now, tg_id),
            )
            await db.commit()

    async def get_user(self, tg_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM users WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def set_search_active(self, tg_id: int, active: bool) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE users SET search_active=?, updated_at=? WHERE tg_id=?',
                (1 if active else 0, now, tg_id),
            )
            await db.commit()

    async def get_setting(self, key: str, default: str = '') -> str:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT value FROM settings WHERE key=?', (key,))
            row = await cursor.fetchone()
            return row[0] if row else default

    async def set_setting(self, key: str, value: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                (key, value),
            )
            await db.commit()

    async def add_template(self, name: str, source_chat_id: int, source_message_id: int) -> int:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'INSERT INTO templates(name, source_chat_id, source_message_id, created_at) VALUES(?, ?, ?, ?)',
                (name, source_chat_id, source_message_id, now),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def list_templates(self) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM templates ORDER BY id DESC')
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def get_template(self, template_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM templates WHERE id=?', (template_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def schedule_message(self, tg_id: int, kind: str, due_in_sec: int, payload: dict[str, Any] | None = None) -> int:
        due = (datetime.now(UTC) + timedelta(seconds=max(0, due_in_sec))).isoformat()
        now = datetime.now(UTC).isoformat()
        payload_json = json.dumps(payload or {}, ensure_ascii=False)
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'INSERT INTO scheduled_messages(tg_id, kind, due_at, payload_json, created_at) VALUES (?, ?, ?, ?, ?)',
                (tg_id, kind, due, payload_json, now),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def cancel_pending_by_kind(self, tg_id: int, kind: str) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE scheduled_messages SET status='cancelled' WHERE tg_id=? AND kind=? AND status='pending'",
                (tg_id, kind),
            )
            await db.commit()

    async def get_due_messages(self, limit: int = 100) -> list[dict[str, Any]]:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                '''
                SELECT * FROM scheduled_messages
                WHERE status='pending' AND due_at <= ?
                ORDER BY due_at ASC
                LIMIT ?
                ''',
                (now, limit),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def mark_message_sent(self, msg_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE scheduled_messages SET status='sent' WHERE id=?", (msg_id,))
            await db.commit()

    async def mark_message_failed(self, msg_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE scheduled_messages SET status='failed' WHERE id=?", (msg_id,))
            await db.commit()

    async def list_user_ids(self) -> list[int]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT tg_id FROM users WHERE accepted_terms=1')
            rows = await cursor.fetchall()
            return [int(row[0]) for row in rows]

    async def list_active_search_user_ids(self) -> list[int]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT tg_id FROM users WHERE accepted_terms=1 AND search_active=1')
            rows = await cursor.fetchall()
            return [int(row[0]) for row in rows]

    async def stats(self) -> dict[str, int]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT COUNT(*) FROM users')
            users_count = int((await cursor.fetchone())[0])

            cursor = await db.execute('SELECT COUNT(*) FROM users WHERE accepted_terms=1')
            accepted_count = int((await cursor.fetchone())[0])

            cursor = await db.execute("SELECT COUNT(*) FROM scheduled_messages WHERE status='pending'")
            pending_count = int((await cursor.fetchone())[0])

        return {
            'users': users_count,
            'accepted': accepted_count,
            'pending_messages': pending_count,
        }

    async def ensure_ui_state(self, tg_id: int) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR IGNORE INTO ui_state(tg_id, updated_at) VALUES(?, ?)',
                (tg_id, now),
            )
            await db.commit()

    async def get_ui_state(self, tg_id: int) -> dict[str, Any]:
        await self.ensure_ui_state(tg_id)
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM ui_state WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            return dict(row) if row else {}

    async def set_main_message(self, tg_id: int, chat_id: int, message_id: int) -> None:
        now = datetime.now(UTC).isoformat()
        await self.ensure_ui_state(tg_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                '''
                UPDATE ui_state
                SET main_chat_id=?, main_message_id=?, updated_at=?
                WHERE tg_id=?
                ''',
                (chat_id, message_id, now, tg_id),
            )
            await db.commit()

    async def bump_action_seq(self, tg_id: int) -> int:
        now = datetime.now(UTC).isoformat()
        await self.ensure_ui_state(tg_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE ui_state SET action_seq = action_seq + 1, updated_at=? WHERE tg_id=?',
                (now, tg_id),
            )
            cursor = await db.execute('SELECT action_seq FROM ui_state WHERE tg_id=?', (tg_id,))
            seq = int((await cursor.fetchone())[0])
            await db.commit()
            return seq

    async def add_temp_message(
        self,
        tg_id: int,
        chat_id: int,
        message_id: int,
        current_action_seq: int,
        ttl_actions: int = 3,
        important: bool = False,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        expire_on = current_action_seq + ttl_actions
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                '''
                INSERT INTO temp_messages(tg_id, chat_id, message_id, expire_on_action_seq, important, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ''',
                (tg_id, chat_id, message_id, expire_on, 1 if important else 0, now),
            )
            await db.commit()

    async def get_expired_temp_messages(self, tg_id: int, action_seq: int) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                '''
                SELECT * FROM temp_messages
                WHERE tg_id=? AND important=0 AND expire_on_action_seq <= ?
                ''',
                (tg_id, action_seq),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def list_temp_messages(self, tg_id: int, important: bool | None = None) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if important is None:
                cursor = await db.execute(
                    'SELECT * FROM temp_messages WHERE tg_id=? ORDER BY id ASC',
                    (tg_id,),
                )
            else:
                cursor = await db.execute(
                    'SELECT * FROM temp_messages WHERE tg_id=? AND important=? ORDER BY id ASC',
                    (tg_id, 1 if important else 0),
                )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def delete_temp_message_record(self, tg_id: int, message_id: int) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('DELETE FROM temp_messages WHERE tg_id=? AND message_id=?', (tg_id, message_id))
            await db.commit()

    async def get_search_prefs(self, tg_id: int) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR IGNORE INTO search_prefs(tg_id, updated_at) VALUES(?, ?)',
                (tg_id, now),
            )
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM search_prefs WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            await db.commit()
            return dict(row) if row else {}

    async def update_search_pref(self, tg_id: int, field: str, value: Any) -> None:
        allowed_search_pref_fields = {
            'risk_mode',
            'target_profile',
            'scan_window_sec',
            'exchanges_mode',
        }
        if field not in allowed_search_pref_fields:
            raise ValueError(f'Disallowed field: {field}')
        now = datetime.now(UTC).isoformat()
        await self.get_search_prefs(tg_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                f'UPDATE search_prefs SET {field}=?, updated_at=? WHERE tg_id=?',
                (value, now, tg_id),
            )
            await db.commit()

    async def get_user_currency(self, tg_id: int) -> str:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT display_currency FROM user_prefs WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            return str(row[0]) if row and row[0] else ''

    async def has_user_currency(self, tg_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT 1 FROM user_prefs WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            return row is not None

    async def set_user_currency(self, tg_id: int, currency: str) -> None:
        now = datetime.now(UTC).isoformat()
        cur = currency.upper().strip()
        if cur not in {'USD', 'EUR', 'RUB', 'UAH'}:
            cur = 'USD'
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                '''
                INSERT INTO user_prefs(tg_id, display_currency, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    display_currency=excluded.display_currency,
                    updated_at=excluded.updated_at
                ''',
                (tg_id, cur, now),
            )
            await db.commit()

    async def add_balance(self, tg_id: int, amount: float) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE users SET balance = balance + ?, updated_at=? WHERE tg_id=?',
                (amount, now, tg_id),
            )
            await db.commit()

    async def set_user_balance(self, tg_id: int, amount: float) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'UPDATE users SET balance=?, updated_at=? WHERE tg_id=?',
                (float(amount), now, tg_id),
            )
            await db.commit()

    async def set_referrer(self, invitee_tg_id: int, inviter_tg_id: int) -> bool:
        if invitee_tg_id == inviter_tg_id:
            return False
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT inviter_tg_id FROM referrals WHERE invitee_tg_id=?', (invitee_tg_id,))
            exists = await cursor.fetchone()
            if exists:
                return False
            await db.execute(
                'INSERT INTO referrals(inviter_tg_id, invitee_tg_id, created_at) VALUES (?, ?, ?)',
                (inviter_tg_id, invitee_tg_id, now),
            )
            await db.commit()
            return True

    async def get_referrer(self, invitee_tg_id: int) -> int | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT inviter_tg_id FROM referrals WHERE invitee_tg_id=?', (invitee_tg_id,))
            row = await cursor.fetchone()
            return int(row[0]) if row else None

    async def count_qualified_referrals(self, inviter_tg_id: int, min_balance: float) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                '''
                SELECT COUNT(*)
                FROM referrals r
                JOIN users u ON u.tg_id = r.invitee_tg_id
                WHERE r.inviter_tg_id=?
                  AND u.accepted_terms=1
                  AND u.balance >= ?
                ''',
                (inviter_tg_id, float(min_balance)),
            )
            return int((await cursor.fetchone())[0])

    async def get_verification_status(self, tg_id: int) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR IGNORE INTO verification_status(tg_id, status, updated_at) VALUES(?, ?, ?)',
                (tg_id, 'none', now),
            )
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM verification_status WHERE tg_id=?', (tg_id,))
            row = await cursor.fetchone()
            await db.commit()
            return dict(row) if row else {'tg_id': tg_id, 'status': 'none', 'method': None, 'updated_at': now}

    async def set_verification_status(self, tg_id: int, status: str, method: str | None = None) -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                '''
                INSERT INTO verification_status(tg_id, status, method, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                    status=excluded.status,
                    method=excluded.method,
                    updated_at=excluded.updated_at
                ''',
                (tg_id, status, method, now),
            )
            await db.commit()

    async def count_search_active_users(self) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute('SELECT COUNT(*) FROM users WHERE search_active=1 AND accepted_terms=1')
            return int((await cursor.fetchone())[0])

    async def payment_stats(self) -> dict[str, float]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM payments")
            total = int((await cursor.fetchone())[0])
            cursor = await db.execute("SELECT COUNT(*) FROM payments WHERE status='pending_review'")
            pending_review = int((await cursor.fetchone())[0])
            cursor = await db.execute("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status='approved'")
            approved_volume = float((await cursor.fetchone())[0] or 0)
        return {
            'total': total,
            'pending_review': pending_review,
            'approved_volume': approved_volume,
        }

    async def create_payment(
        self,
        tg_id: int,
        method: str,
        currency: str,
        amount: float,
        status: str = 'pending',
        crypto_asset: str = '',
        crypto_invoice_id: str = '',
        crypto_pay_url: str = '',
        receipt_file_id: str = '',
    ) -> int:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                '''
                INSERT INTO payments(
                    tg_id, method, currency, amount, status,
                    crypto_asset, crypto_invoice_id, crypto_pay_url, receipt_file_id,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    tg_id, method, currency, float(amount), status,
                    crypto_asset, crypto_invoice_id, crypto_pay_url, receipt_file_id,
                    now, now,
                ),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def get_payment(self, payment_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute('SELECT * FROM payments WHERE id=?', (payment_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def update_payment(
        self,
        payment_id: int,
        *,
        status: str | None = None,
        receipt_file_id: str | None = None,
        reviewed_by: int | None = None,
        review_note: str | None = None,
        crypto_invoice_id: str | None = None,
        crypto_pay_url: str | None = None,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        fields: list[str] = ['updated_at=?']
        values: list[Any] = [now]
        if status is not None:
            fields.append('status=?')
            values.append(status)
        if receipt_file_id is not None:
            fields.append('receipt_file_id=?')
            values.append(receipt_file_id)
        if reviewed_by is not None:
            fields.append('reviewed_by=?')
            values.append(reviewed_by)
        if review_note is not None:
            fields.append('review_note=?')
            values.append(review_note)
        if crypto_invoice_id is not None:
            fields.append('crypto_invoice_id=?')
            values.append(crypto_invoice_id)
        if crypto_pay_url is not None:
            fields.append('crypto_pay_url=?')
            values.append(crypto_pay_url)
        values.append(payment_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"UPDATE payments SET {', '.join(fields)} WHERE id=?", tuple(values))
            await db.commit()

    async def list_user_payments(self, tg_id: int, limit: int = 10) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM payments WHERE tg_id=? ORDER BY id DESC LIMIT ?',
                (tg_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def list_user_payments_page(
        self,
        tg_id: int,
        *,
        status: str = 'all',
        page: int = 0,
        page_size: int = 6,
    ) -> tuple[list[dict[str, Any]], int]:
        page = max(0, int(page))
        offset = page * page_size
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if status == 'all':
                c_total = await db.execute('SELECT COUNT(*) FROM payments WHERE tg_id=?', (tg_id,))
                total = int((await c_total.fetchone())[0])
                c_rows = await db.execute(
                    'SELECT * FROM payments WHERE tg_id=? ORDER BY id DESC LIMIT ? OFFSET ?',
                    (tg_id, page_size, offset),
                )
            else:
                c_total = await db.execute(
                    'SELECT COUNT(*) FROM payments WHERE tg_id=? AND status=?',
                    (tg_id, status),
                )
                total = int((await c_total.fetchone())[0])
                c_rows = await db.execute(
                    'SELECT * FROM payments WHERE tg_id=? AND status=? ORDER BY id DESC LIMIT ? OFFSET ?',
                    (tg_id, status, page_size, offset),
                )
            rows = await c_rows.fetchall()
            return [dict(x) for x in rows], total

    async def list_pending_manual_payments(self, limit: int = 20) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                '''
                SELECT * FROM payments
                WHERE method='manual' AND status='pending_review'
                ORDER BY id ASC
                LIMIT ?
                ''',
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def add_user_event(self, tg_id: int, kind: str, details: str = '') -> None:
        now = datetime.now(UTC).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT INTO user_events(tg_id, kind, details, created_at) VALUES (?, ?, ?, ?)',
                (tg_id, kind, details, now),
            )
            await db.commit()

    async def list_user_events(self, tg_id: int, limit: int = 8) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM user_events WHERE tg_id=? ORDER BY id DESC LIMIT ?',
                (tg_id, limit),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def has_user_event_kind(self, tg_id: int, kind: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                'SELECT 1 FROM user_events WHERE tg_id=? AND kind=? LIMIT 1',
                (tg_id, kind),
            )
            row = await cursor.fetchone()
            return row is not None

    async def list_recent_users(self, limit: int = 50) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM users ORDER BY datetime(created_at) DESC LIMIT ?',
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def list_top_balances(self, limit: int = 20) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                '''
                SELECT tg_id, username, first_name, balance, search_active
                FROM users
                WHERE accepted_terms=1
                ORDER BY balance DESC
                LIMIT ?
                ''',
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def list_recent_payments(self, limit: int = 100) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM payments ORDER BY id DESC LIMIT ?',
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]

    async def list_recent_events(self, limit: int = 150) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                'SELECT * FROM user_events ORDER BY id DESC LIMIT ?',
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(x) for x in rows]
