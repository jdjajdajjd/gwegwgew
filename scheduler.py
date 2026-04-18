from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import FSInputFile

from .db import Database
from .keyboards import hide_kb
from .texts import (
    default_inactivity_payload,
    default_onboarding_payload,
    default_signal_payload,
)

SIGNAL_IMAGE = Path(__file__).resolve().parent.parent / 'design' / 'main' / 'newsdelka.png'


async def send_by_kind(bot: Bot, db: Database, tg_id: int, kind: str, payload_json: str | None) -> None:
    payload = json.loads(payload_json) if payload_json else {}
    template_id = payload.get('template_id')

    if template_id and kind != 'search_signal':
        template = await db.get_template(int(template_id))
        if template:
            await bot.copy_message(
                chat_id=tg_id,
                from_chat_id=template['source_chat_id'],
                message_id=template['source_message_id'],
            )
            return

    if kind == 'onboarding':
        text, entities = default_onboarding_payload()
        sent = await bot.send_message(tg_id, text, entities=entities, parse_mode=None)
        await bot.edit_message_reply_markup(chat_id=tg_id, message_id=sent.message_id, reply_markup=hide_kb(sent.message_id))
        ui = await db.get_ui_state(tg_id)
        await db.add_temp_message(tg_id, tg_id, sent.message_id, int(ui.get('action_seq', 0)), ttl_actions=3, important=True)
    elif kind == 'search_signal':
        text, entities = default_signal_payload()
        if SIGNAL_IMAGE.exists():
            sent = await bot.send_photo(
                tg_id,
                photo=FSInputFile(str(SIGNAL_IMAGE)),
                caption=text,
                caption_entities=entities,
                parse_mode=None,
            )
        else:
            sent = await bot.send_message(tg_id, text, entities=entities, parse_mode=None)
        await bot.edit_message_reply_markup(chat_id=tg_id, message_id=sent.message_id, reply_markup=hide_kb(sent.message_id))
        ui = await db.get_ui_state(tg_id)
        await db.add_temp_message(tg_id, tg_id, sent.message_id, int(ui.get('action_seq', 0)), ttl_actions=3, important=True)
    elif kind == 'inactivity_ping':
        text, entities = default_inactivity_payload()
        sent = await bot.send_message(tg_id, text, entities=entities, parse_mode=None)
        await bot.edit_message_reply_markup(chat_id=tg_id, message_id=sent.message_id, reply_markup=hide_kb(sent.message_id))
        ui = await db.get_ui_state(tg_id)
        await db.add_temp_message(tg_id, tg_id, sent.message_id, int(ui.get('action_seq', 0)), ttl_actions=3, important=True)
    elif kind == 'broadcast':
        text = payload.get('text', 'Skadi update')
        await bot.send_message(tg_id, text)


async def scheduler_loop(bot: Bot, db: Database, poll_interval_sec: int) -> None:
    logging.info('Scheduler started with interval=%ss', poll_interval_sec)
    while True:
        try:
            due = await db.get_due_messages(limit=100)
            for item in due:
                msg_id = int(item['id'])
                try:
                    await send_by_kind(
                        bot=bot,
                        db=db,
                        tg_id=int(item['tg_id']),
                        kind=str(item['kind']),
                        payload_json=item['payload_json'],
                    )
                    await db.mark_message_sent(msg_id)
                except TelegramNetworkError:
                    logging.warning('Scheduler network issue for message %s, keep pending for retry', msg_id)
                except Exception:
                    logging.exception('Failed to send scheduled message %s', msg_id)
                    continue
        except Exception:
            logging.exception('Scheduler iteration failed')

        await asyncio.sleep(max(1, poll_interval_sec))
