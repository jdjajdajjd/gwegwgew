from __future__ import annotations

import asyncio
import contextlib
import csv
import io
import json
import logging
import socket
import uuid
from datetime import datetime
from pathlib import Path

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ChosenInlineResult,
    FSInputFile,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    InlineQuery,
    InlineQueryResultArticle,
    InlineQueryResultCachedPhoto,
    InputMediaPhoto,
    InputTextMessageContent,
    Message,
    MessageEntity,
)

from .config import load_settings
from .db import Database
from .keyboards import (
    admin_automation_kb,
    admin_payments_queue_kb,
    admin_user_actions_kb,
    admin_payment_review_kb,
    admin_kb,
    admin_inline_template_kb,
    admin_content_kb,
    admin_verification_rules_kb,
    deals_kb,
    deals_kb_raw,
    currency_pick_kb,
    hide_kb,
    main_kb_raw,
    payment_check_kb_raw,
    profile_kb,
    search_hub_kb_raw,
    search_params_kb_raw,
    settings_kb_raw,
    settings_currency_kb_raw,
    state_back_kb,
    support_kb,
    terms_kb,
    topup_crypto_assets_kb_raw,
    topup_history_kb_raw,
    topup_hub_kb_raw,
    topup_manual_currency_kb_raw,
    withdraw_kb_raw,
    withdraw_referrals_kb_raw,
    back_to_main_kb,
)
from .premium_emoji import build_text_with_custom_emoji, icon_id
from .profile_card import generate_profile_card
from .scheduler import scheduler_loop
from .texts import (
    _build_screen,
    default_signal_payload,
    deals_payload,
    main_menu_payload,
    offer_payload,
    profile_payload,
    rules_declined_html,
    rules_intro_html,
    currency_prompt_html,
    search_params_payload,
    search_screen_payload,
    settings_payload,
    settings_currency_payload,
    support_payload,
    terms_payload,
    topup_crypto_invoice_payload,
    topup_crypto_payload,
    topup_history_payload,
    topup_manual_payload,
    topup_payload,
    withdraw_payload,
    withdraw_referrals_payload,
)

router = Router()

MAIN_MENU_IMAGE = Path(__file__).resolve().parent.parent / 'design' / 'main' / 'glavnoemenu.png'
SIGNAL_IMAGE = Path(__file__).resolve().parent.parent / 'design' / 'main' / 'newsdelka.png'
LOADING_IMAGE = Path(__file__).resolve().parent.parent / 'design' / 'main' / 'loading.png'
RAW_FORCE_IPV4 = True
RAW_REQUEST_TIMEOUT_SEC = 45
RAW_PROXY: str | None = None


class AdminStates(StatesGroup):
    waiting_delay = State()
    waiting_template_name = State()
    waiting_template_message = State()
    waiting_broadcast = State()
    waiting_support_username = State()
    waiting_cryptobot_token = State()
    waiting_rules_link = State()
    waiting_user_lookup = State()
    waiting_user_balance = State()
    waiting_broadcast_now = State()
    waiting_inline_template_message = State()
    waiting_content_withdraw_why_message = State()
    waiting_verif_fee = State()
    waiting_verif_friends = State()
    waiting_verif_min_balance = State()
    waiting_inline_title = State()
    waiting_inline_description = State()
    waiting_inline_btn_text = State()
    waiting_inline_btn_url = State()
    waiting_ref_before = State()
    waiting_ref_after = State()


class PaymentStates(StatesGroup):
    waiting_manual_amount = State()
    waiting_manual_receipt = State()
    waiting_crypto_amount = State()


def is_admin_id(admin_ids: set[int], user_id: int) -> bool:
    return user_id in admin_ids


async def refresh_inactivity(db: Database, tg_id: int) -> None:
    await db.cancel_pending_by_kind(tg_id, 'inactivity_ping')
    delay = int(await db.get_setting('inactivity_delay_sec', '3600'))
    template_id = (await db.get_setting('inactivity_template_id', '')).strip()
    payload = {'template_id': int(template_id)} if template_id.isdigit() else {}
    await db.schedule_message(tg_id, 'inactivity_ping', delay, payload)


def _parse_start_ref(text: str | None) -> int | None:
    raw = (text or '').strip()
    if not raw.startswith('/start'):
        return None
    parts = raw.split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if payload.startswith('ref_') and payload[4:].isdigit():
        return int(payload[4:])
    return None


async def _verification_cfg(db: Database) -> tuple[int, int, int]:
    fee = int((await db.get_setting('verification_fee_usd', '150')).strip() or '150')
    cnt = int((await db.get_setting('verification_referral_count', '3')).strip() or '3')
    min_bal = int((await db.get_setting('verification_referral_min_balance', '150')).strip() or '150')
    return fee, cnt, min_bal


async def ensure_accepted(db: Database, tg_id: int) -> bool:
    row = await db.get_user(tg_id)
    return bool(row and int(row['accepted_terms']) == 1)


async def cleanup_old_temp(bot: Bot, db: Database, tg_id: int) -> None:
    seq = await db.bump_action_seq(tg_id)
    expired = await db.get_expired_temp_messages(tg_id, seq)
    for item in expired:
        try:
            await bot.delete_message(chat_id=int(item['chat_id']), message_id=int(item['message_id']))
        except TelegramNetworkError:
            pass
        await db.delete_temp_message_record(tg_id, int(item['message_id']))


async def dismiss_temp_messages(bot: Bot, db: Database, tg_id: int) -> None:
    items = await db.list_temp_messages(tg_id, important=False)
    for item in items:
        try:
            await bot.delete_message(chat_id=int(item['chat_id']), message_id=int(item['message_id']))
        except TelegramNetworkError:
            pass
        await db.delete_temp_message_record(tg_id, int(item['message_id']))


async def cleanup_user_input_message(message: Message) -> None:
    with contextlib.suppress(TelegramNetworkError):
        await message.delete()


async def send_temp_message(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    text: str,
    entities=None,
    important: bool = False,
    reply_markup=None,
) -> Message:
    if not important:
        await dismiss_temp_messages(bot, db, tg_id)
    msg = await bot.send_message(chat_id=chat_id, text=text, entities=entities, parse_mode=None, reply_markup=reply_markup)
    if reply_markup is None:
        try:
            await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg.message_id, reply_markup=hide_kb(msg.message_id))
        except TelegramNetworkError:
            pass

    ui = await db.get_ui_state(tg_id)
    current_seq = int(ui.get('action_seq', 0))
    await db.add_temp_message(
        tg_id=tg_id,
        chat_id=chat_id,
        message_id=msg.message_id,
        current_action_seq=current_seq,
        ttl_actions=3,
        important=important,
    )
    return msg


async def send_temp_photo(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    photo,
    caption: str | None = None,
    important: bool = False,
) -> Message:
    if not important:
        await dismiss_temp_messages(bot, db, tg_id)
    msg = await bot.send_photo(chat_id=chat_id, photo=photo, caption=caption or '')
    await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg.message_id, reply_markup=hide_kb(msg.message_id))

    ui = await db.get_ui_state(tg_id)
    current_seq = int(ui.get('action_seq', 0))
    await db.add_temp_message(
        tg_id=tg_id,
        chat_id=chat_id,
        message_id=msg.message_id,
        current_action_seq=current_seq,
        ttl_actions=3,
        important=important,
    )
    return msg


async def send_temp_document(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    document,
    caption: str | None = None,
    important: bool = False,
) -> Message:
    if not important:
        await dismiss_temp_messages(bot, db, tg_id)
    msg = await bot.send_document(chat_id=chat_id, document=document, caption=caption or '')
    await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg.message_id, reply_markup=hide_kb(msg.message_id))

    ui = await db.get_ui_state(tg_id)
    current_seq = int(ui.get('action_seq', 0))
    await db.add_temp_message(
        tg_id=tg_id,
        chat_id=chat_id,
        message_id=msg.message_id,
        current_action_seq=current_seq,
        ttl_actions=3,
        important=important,
    )
    return msg


async def render_screen(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    caption: str,
    caption_entities,
    reply_markup,
    image_path: Path | None = None,
) -> None:
    state = await db.get_ui_state(tg_id)
    main_message_id = state.get('main_message_id')

    selected_image = image_path if image_path and image_path.exists() else MAIN_MENU_IMAGE
    photo = FSInputFile(str(selected_image))

    if main_message_id:
        try:
            media = InputMediaPhoto(media=photo, caption=caption, caption_entities=caption_entities, parse_mode=None)
            await bot.edit_message_media(
                chat_id=chat_id,
                message_id=int(main_message_id),
                media=media,
                reply_markup=reply_markup,
            )
            return
        except Exception:
            pass

    sent = await bot.send_photo(
        chat_id=chat_id,
        photo=photo,
        caption=caption,
        caption_entities=caption_entities,
        parse_mode=None,
        reply_markup=reply_markup,
    )
    await db.set_main_message(tg_id, chat_id, sent.message_id)


async def _api_post(bot: Bot, method: str, payload: dict, file_path: Path | None = None) -> dict:
    url = f'https://api.telegram.org/bot{bot.token}/{method}'
    family = socket.AF_INET if RAW_FORCE_IPV4 else socket.AF_UNSPEC
    timeout = aiohttp.ClientTimeout(total=RAW_REQUEST_TIMEOUT_SEC, connect=min(20, RAW_REQUEST_TIMEOUT_SEC))
    connector = aiohttp.TCPConnector(
        family=family,
        ttl_dns_cache=300,
        limit_per_host=10,
        enable_cleanup_closed=True,
    )
    async with aiohttp.ClientSession(connector=connector, timeout=timeout, trust_env=True) as session:
        for attempt in range(3):
            try:
                if file_path:
                    form = aiohttp.FormData()
                    for k, v in payload.items():
                        form.add_field(k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                    with open(file_path, 'rb') as fp:
                        form.add_field('photo', fp, filename=file_path.name, content_type='image/png')
                        async with session.post(url, data=form, proxy=RAW_PROXY) as response:
                            return await response.json()
                async with session.post(url, json=payload, proxy=RAW_PROXY) as response:
                    return await response.json()
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                if attempt == 2:
                    raise
                await asyncio.sleep(1.0 + attempt)
    return {'ok': False}


async def _cryptobot_api(method: str, token: str, payload: dict) -> dict:
    url = f'https://pay.crypt.bot/api/{method}'
    headers = {
        'Crypto-Pay-API-Token': token,
        'Content-Type': 'application/json',
    }
    timeout = aiohttp.ClientTimeout(total=20, connect=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(url, headers=headers, json=payload) as response:
            return await response.json()


async def render_screen_raw(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    caption: str,
    caption_entities,
    reply_markup_raw: dict,
    image_path: Path | None = None,
) -> None:
    state = await db.get_ui_state(tg_id)
    main_message_id = state.get('main_message_id')
    selected_image = image_path if image_path and image_path.exists() else MAIN_MENU_IMAGE

    if main_message_id:
        resp = await _api_post(
            bot,
            'editMessageMedia',
            {
                'chat_id': chat_id,
                'message_id': int(main_message_id),
                'media': {
                    'type': 'photo',
                    'media': 'attach://photo',
                    'caption': caption,
                    'caption_entities': [x.model_dump(exclude_none=True) for x in caption_entities],
                    'parse_mode': None,
                },
                'reply_markup': reply_markup_raw,
            },
            file_path=selected_image,
        )
        if resp.get('ok'):
            return

    resp = await _api_post(
        bot,
        'sendPhoto',
        {
            'chat_id': str(chat_id),
            'caption': caption,
            'caption_entities': [x.model_dump(exclude_none=True) for x in caption_entities],
            'reply_markup': reply_markup_raw,
        },
        file_path=selected_image,
    )
    if resp.get('ok'):
        msg_id = int(resp['result']['message_id'])
        await db.set_main_message(tg_id, chat_id, msg_id)


async def render_loading_panel_raw(bot: Bot, db: Database, tg_id: int, chat_id: int, text: str = 'Загрузка...') -> None:
    await render_loading_panel_raw_detailed(bot, db, tg_id, chat_id, title=text)


async def render_loading_panel_raw_detailed(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    *,
    title: str,
    body: str = 'Подготавливаем интерфейс и аккуратно обновляем экран.',
    icon_key: str = 'loading',
) -> None:
    text, entities = _build_screen(
        icon_key,
        (title or 'Загрузка...').strip(),
        [(None, body)],
        'Пожалуйста, подождите:',
    )
    await render_screen_raw(
        bot,
        db,
        tg_id,
        chat_id,
        text,
        entities,
        {
            'inline_keyboard': [[{
                'text': 'Выполняем операцию',
                'callback_data': 'noop',
                'icon_custom_emoji_id': icon_id(icon_key),
            }]]
        },
        image_path=LOADING_IMAGE if LOADING_IMAGE.exists() else None,
    )


def _back_panel_kb_raw(target: str, waiting_text: str = 'Ожидаю следующий шаг') -> dict:
    return {
        'inline_keyboard': [
            [{
                'text': waiting_text,
                'callback_data': 'noop',
                'icon_custom_emoji_id': icon_id('clock'),
            }],
            [{
                'text': 'Назад',
                'callback_data': f'state_back:{target}',
                'icon_custom_emoji_id': icon_id('arrow_left'),
            }],
        ]
    }


async def render_flow_prompt_raw(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    *,
    icon_key: str,
    title: str,
    body: str,
    back_target: str,
    waiting_text: str,
    image_path: Path | None = None,
) -> None:
    text, entities = _build_screen(
        icon_key,
        title,
        [(None, body)],
        'Отправьте ответ следующим сообщением:',
    )
    await render_screen_raw(
        bot,
        db,
        tg_id,
        chat_id,
        text,
        entities,
        _back_panel_kb_raw(back_target, waiting_text),
        image_path=image_path,
    )


async def render_notice_panel_raw(
    bot: Bot,
    db: Database,
    tg_id: int,
    chat_id: int,
    *,
    icon_key: str,
    title: str,
    body: str,
    keyboard_raw: dict,
    image_path: Path | None = None,
) -> None:
    text, entities = _build_screen(
        icon_key,
        title,
        [(None, body)],
        'Выберите действие ниже:',
    )
    await render_screen_raw(bot, db, tg_id, chat_id, text, entities, keyboard_raw, image_path=image_path)


def _prompt_payload(icon_key: str, title: str, body: str) -> tuple[str, list[MessageEntity]]:
    text, entities = build_text_with_custom_emoji([
        (icon_key, f'{title}\n'),
        (None, body),
    ])
    title_pos = text.find(title)
    if title_pos >= 0:
        entities.append(
            MessageEntity(
                type='bold',
                offset=len(text[:title_pos].encode('utf-16-le')) // 2,
                length=len(title.encode('utf-16-le')) // 2,
            )
        )
    return text, entities


def _admin_panel_payload() -> tuple[str, list[MessageEntity]]:
    return _prompt_payload('settings', 'Админ-панель', 'Управление ботом и пользователями.')


async def show_main_home(bot: Bot, db: Database, tg_id: int, chat_id: int) -> None:
    text, entities = main_menu_payload()
    support_username = await db.get_setting('support_username', '@your_support_handle')
    await render_screen_raw(bot, db, tg_id, chat_id, text, entities, main_kb_raw(support_username))


@router.message(Command('start'))
async def start_cmd(message: Message, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user:
        return

    existing = await db.get_user(user.id)
    registration_enabled = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    if not registration_enabled and not existing:
        await message.answer('Регистрация временно закрыта. Попробуйте позже.')
        return

    await db.upsert_user(
        tg_id=user.id,
        username=user.username,
        first_name=user.first_name,
        is_admin=is_admin_id(admin_ids, user.id),
    )
    referrer = _parse_start_ref(message.text)
    if referrer and referrer != user.id:
        try:
            linked = await db.set_referrer(user.id, referrer)
            if linked:
                await db.add_user_event(user.id, 'ref_linked', f'inviter={referrer}')
        except Exception:
            logging.warning('Failed to set referrer for %s', user.id, exc_info=True)

    await db.add_user_event(user.id, 'start', 'command /start')

    await cleanup_old_temp(message.bot, db, user.id)

    if await ensure_accepted(db, user.id):
        if await db.has_user_currency(user.id):
            await show_main_home(message.bot, db, user.id, message.chat.id)
            await refresh_inactivity(db, user.id)
            return
        text, entities = currency_prompt_html()
        await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=currency_pick_kb())
        return

    rules_link = await db.get_setting('rules_link', 'https://example.com/rules')
    text, entities = rules_intro_html(rules_link)
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=terms_kb())


@router.callback_query(F.data.startswith('hide:'))
async def cb_hide_temp(callback: CallbackQuery, db: Database) -> None:
    await callback.answer('Скрыто')
    if not callback.message:
        return
    tg_id = callback.from_user.id
    try:
        await callback.message.delete()
    except TelegramNetworkError:
        pass
    await db.delete_temp_message_record(tg_id, callback.message.message_id)


@router.callback_query(F.data == 'noop')
async def cb_noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith('state_back:'))
async def cb_state_back(callback: CallbackQuery, db: Database, state: FSMContext, admin_ids: set[int]) -> None:
    await callback.answer()
    await state.clear()
    target = str(callback.data).split(':', 1)[1]
    uid = callback.from_user.id

    if target == 'home':
        if callback.message:
            await show_main_home(callback.bot, db, uid, callback.message.chat.id)
            await refresh_inactivity(db, uid)
        return

    if target == 'topup':
        if callback.message:
            text, entities = topup_payload()
            await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, topup_hub_kb_raw())
            await refresh_inactivity(db, uid)
        return

    if target == 'search':
        row = await db.get_user(uid)
        prefs = await db.get_search_prefs(uid)
        active = bool(int(row['search_active'])) if row else False
        if callback.message:
            text, entities = search_screen_payload(active=active, prefs=prefs)
            await render_screen_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                text,
                entities,
                search_hub_kb_raw(active),
            )
            await refresh_inactivity(db, uid)
        return

    if target == 'admin':
        if is_admin_id(admin_ids, uid) and callback.message:
            text, entities = _admin_panel_payload()
            await callback.message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_kb())
        return


@router.callback_query(F.data == 'terms_decline')
async def cb_terms_decline(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        text, entities = rules_declined_html()
        await callback.message.edit_text(text=text, entities=entities, parse_mode=None, reply_markup=terms_kb())


@router.callback_query(F.data == 'terms_accept')
async def cb_terms_accept(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    await callback.answer('Принято')

    row = await db.get_user(user.id)
    if not row:
        if callback.message:
            text, entities = _prompt_payload('warning', 'Регистрация', 'Сначала завершите регистрацию через /start')
            await send_temp_message(callback.bot, db, user.id, callback.message.chat.id, text, entities)
        return

    await cleanup_old_temp(callback.bot, db, user.id)
    await db.accept_terms(user.id)
    await db.add_user_event(user.id, 'terms_accepted', 'accepted terms')
    if callback.message:
        text, entities = currency_prompt_html()
        await callback.message.edit_text(text=text, entities=entities, parse_mode=None, reply_markup=currency_pick_kb())


@router.callback_query(F.data.startswith('currency_set:'))
async def cb_currency_set(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    currency = str(callback.data).split(':', 1)[1].upper()
    if currency not in {'USD', 'EUR', 'RUB', 'UAH'}:
        await callback.answer('Неверная валюта', show_alert=True)
        return
    await callback.answer('Валюта сохранена')
    await db.set_user_currency(user.id, currency)
    await db.add_user_event(user.id, 'currency_set', currency)

    delay = int(await db.get_setting('onboarding_delay_sec', '120'))
    template_id = (await db.get_setting('onboarding_template_id', '')).strip()
    payload = {'template_id': int(template_id)} if template_id.isdigit() else {}
    await db.schedule_message(user.id, 'onboarding', delay, payload)
    await refresh_inactivity(db, user.id)

    if callback.message:
        await show_main_home(callback.bot, db, user.id, callback.message.chat.id)


@router.callback_query(F.data == 'main_home')
async def cb_main_home(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        await show_main_home(callback.bot, db, uid, callback.message.chat.id)
    await refresh_inactivity(db, uid)


@router.callback_query(F.data == 'main_profile')
async def cb_profile(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    user = callback.from_user
    await callback.answer()
    await state.clear()

    row = await db.get_user(user.id)
    if not row or int(row['accepted_terms']) != 1:
        if callback.message:
            text, entities = _prompt_payload('warning', 'Регистрация', 'Сначала завершите регистрацию через /start')
            await send_temp_message(callback.bot, db, user.id, callback.message.chat.id, text, entities)
        return

    await cleanup_old_temp(callback.bot, db, user.id)
    search_status = 'активен' if int(row['search_active']) == 1 else 'не активен'
    currency = await db.get_user_currency(user.id) or 'USD'
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            title='Формируем профиль',
            body='Подтягиваем данные аккаунта, визуалы и персональную карточку.',
            icon_key='user',
        )
        balance = float(row.get('balance', 0))
        profit_usd = max(0.0, balance * 0.2)
        local_profit = _fmt_local(_currency_convert_usd(profit_usd, currency), currency)
        try:
            avatar_bytes = await _load_user_avatar_bytes(callback.bot, user.id)
            card_path = generate_profile_card(
                tg_id=user.id,
                name=row.get('first_name') or (user.first_name or 'User'),
                balance_usd=balance,
                profit_usd=profit_usd,
                local_profit=local_profit,
                currency=currency,
                local_amount=_currency_convert_usd(profit_usd, currency),
                avatar_bytes=avatar_bytes,
                active=bool(int(row.get('search_active', 0))),
            )
            text, entities = profile_payload(
                first_name=row.get('first_name') or 'User',
                tg_id=int(row['tg_id']),
                balance=balance,
                search_status=search_status,
                currency=currency,
            )
            await render_screen(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                text,
                entities,
                profile_kb(),
                image_path=card_path,
            )
        except Exception:
            logging.exception('Failed to render profile screen for %s', user.id)
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Профиль недоступен',
                body='Не удалось открыть профиль прямо сейчас. Попробуйте еще раз через секунду.',
                keyboard_raw={
                    'inline_keyboard': [[{
                        'text': 'Вернуться домой',
                        'callback_data': 'main_home',
                        'icon_custom_emoji_id': icon_id('arrow_left'),
                    }]]
                },
            )
    await refresh_inactivity(db, user.id)


@router.callback_query(F.data == 'main_withdraw')
async def cb_withdraw(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    user = callback.from_user
    await callback.answer()
    await state.clear()
    row = await db.get_user(user.id)
    if not row or int(row['accepted_terms']) != 1:
        if callback.message:
            text, entities = _prompt_payload('warning', 'Регистрация', 'Сначала завершите регистрацию через /start')
            await send_temp_message(callback.bot, db, user.id, callback.message.chat.id, text, entities)
        return
    await cleanup_old_temp(callback.bot, db, user.id)
    fee_usd, required_referrals, min_balance = await _verification_cfg(db)
    status = await db.get_verification_status(user.id)
    qualified = await db.count_qualified_referrals(user.id, float(min_balance))
    verified = str(status.get('status', 'none')) == 'verified'
    if not verified and qualified >= required_referrals:
        await db.set_verification_status(user.id, 'verified', 'referrals')
        verified = True
    if callback.message:
        text, entities = withdraw_payload(verified, fee_usd, required_referrals, min_balance)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            withdraw_kb_raw(verified, fee_usd),
        )
    await refresh_inactivity(db, user.id)


@router.callback_query(F.data == 'withdraw_verify_buy')
async def cb_withdraw_verify_buy(callback: CallbackQuery, db: Database) -> None:
    await callback.answer('Создаю счет...')
    uid = callback.from_user.id
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            title='Создаем счет на верификацию',
            body='Формируем платежную ссылку и подготавливаем защищенный доступ к оплате.',
            icon_key='money_send',
        )
    token = await db.get_setting('cryptobot_token', '')
    fee_usd, _, _ = await _verification_cfg(db)
    if not token:
        await callback.answer('CryptoBot API token не настроен в админке', show_alert=True)
        if callback.message:
            text, entities = _build_screen(
                'warning',
                'Оплата недоступна',
                [(None, 'CryptoBot API token не настроен в админ-панели.')],
                'Выберите действие ниже:',
            )
            await render_screen_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                text,
                entities,
                {'inline_keyboard': [[{'text': 'Назад', 'callback_data': 'main_withdraw', 'icon_custom_emoji_id': '5395686483896083473'}]]},
            )
        return
    try:
        resp = await asyncio.wait_for(
            _cryptobot_api(
                'createInvoice',
                token,
                {'asset': 'USDT', 'amount': str(fee_usd), 'description': 'Skadi verification fee'},
            ),
            timeout=35,
        )
    except Exception:
        logging.exception('createInvoice failed for user %s', uid)
        await callback.answer('Ошибка связи с платежным шлюзом', show_alert=True)
        if callback.message:
            text, entities = _build_screen(
                'warning',
                'Ошибка счета',
                [(None, 'Не удалось создать счет. Проверьте API token и попробуйте снова.')],
                'Выберите действие ниже:',
            )
            await render_screen_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                text,
                entities,
                {'inline_keyboard': [[{'text': 'Назад', 'callback_data': 'main_withdraw', 'icon_custom_emoji_id': '5395686483896083473'}]]},
            )
        return
    if not resp.get('ok'):
        err = str(resp.get('error', '') or resp.get('description', '') or 'Ошибка создания счета')
        await callback.answer(err[:180], show_alert=True)
        if callback.message:
            text, entities = _build_screen(
                'warning',
                'Ошибка счета',
                [(None, f'Платежный шлюз вернул ошибку: {err[:160]}')],
                'Выберите действие ниже:',
            )
            await render_screen_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                text,
                entities,
                {'inline_keyboard': [[{'text': 'Назад', 'callback_data': 'main_withdraw', 'icon_custom_emoji_id': '5395686483896083473'}]]},
            )
        return
    item = resp.get('result', {})
    invoice_id = str(item.get('invoice_id', ''))
    pay_url = str(item.get('pay_url', ''))
    if not invoice_id or not pay_url:
        await callback.answer('Платежный сервис вернул неполный ответ', show_alert=True)
        if callback.message:
            text, entities = _build_screen(
                'warning',
                'Ошибка счета',
                [(None, 'Платежный сервис вернул неполный ответ. Попробуйте позже.')],
                'Выберите действие ниже:',
            )
            await render_screen_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                text,
                entities,
                {'inline_keyboard': [[{'text': 'Назад', 'callback_data': 'main_withdraw', 'icon_custom_emoji_id': '5395686483896083473'}]]},
            )
        return
    payment_id = await db.create_payment(
        tg_id=uid,
        method='verification',
        currency='USD',
        amount=float(fee_usd),
        status='awaiting_payment',
        crypto_asset='USDT',
        crypto_invoice_id=invoice_id,
        crypto_pay_url=pay_url,
    )
    await db.add_user_event(uid, 'verification_invoice_created', f'#{payment_id} {fee_usd}$')
    if callback.message:
        txt, entities = _build_screen(
            'money_send',
            'Счет создан',
            [
                (None, f'Сумма: {fee_usd}$\n'),
                ('link', f' Ссылка: {pay_url}\n\n'),
                (None, 'После оплаты нажмите кнопку проверки.'),
            ],
            'Выберите действие ниже:',
        )
        kb = {
            'inline_keyboard': [
                [{'text': 'Оплатить', 'url': pay_url, 'icon_custom_emoji_id': '5963103826075456248'}],
                [{'text': 'Проверить оплату', 'callback_data': f'withdraw_verify_check:{payment_id}', 'icon_custom_emoji_id': '5870633910337015697'}],
                [{'text': 'Назад', 'callback_data': 'main_withdraw', 'icon_custom_emoji_id': '5395686483896083473'}],
            ]
        }
        await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, txt, entities, kb)


@router.callback_query(F.data.startswith('withdraw_verify_check:'))
async def cb_withdraw_verify_check(callback: CallbackQuery, db: Database) -> None:
    await callback.answer('Проверяю оплату...')
    uid = callback.from_user.id
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            title='Проверяем оплату верификации',
            body='Сверяем статус счета у платежного провайдера и обновляем доступ к выводу.',
            icon_key='check',
        )
    payment_id = int(str(callback.data).split(':', 1)[1])
    payment = await db.get_payment(payment_id)
    if not payment or int(payment['tg_id']) != uid:
        await callback.answer('Счет не найден', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                icon_key='warning',
                title='Счет не найден',
                body='Не удалось найти счет для верификации. Создайте новый счет или вернитесь к способам подтверждения.',
                keyboard_raw={'inline_keyboard': [[{
                    'text': 'Назад к верификации',
                    'callback_data': 'main_withdraw',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }]]},
            )
        return
    if str(payment.get('status')) == 'approved':
        await callback.answer('Уже подтверждено', show_alert=True)
        if callback.message:
            fee_usd, required_referrals, min_balance = await _verification_cfg(db)
            text, entities = withdraw_payload(True, fee_usd, required_referrals, min_balance)
            await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, withdraw_kb_raw(True, fee_usd))
        return
    token = await db.get_setting('cryptobot_token', '')
    invoice_id = str(payment.get('crypto_invoice_id') or '')
    if not token or not invoice_id:
        await callback.answer('Проверка недоступна', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                icon_key='warning',
                title='Проверка недоступна',
                body='Для этого счета не хватает платежных данных. Создайте новый счет на верификацию и попробуйте снова.',
                keyboard_raw={'inline_keyboard': [[{
                    'text': 'Назад к верификации',
                    'callback_data': 'main_withdraw',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }]]},
            )
        return
    resp = await _cryptobot_api('getInvoices', token, {'invoice_ids': invoice_id})
    if not resp.get('ok'):
        await callback.answer('Ошибка проверки', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                icon_key='warning',
                title='Сервис проверки недоступен',
                body='Платежный провайдер сейчас не отвечает. Подождите немного и повторите проверку позже.',
                keyboard_raw={
                    'inline_keyboard': [
                        [{
                            'text': 'Проверить снова',
                            'callback_data': f'withdraw_verify_check:{payment_id}',
                            'icon_custom_emoji_id': icon_id('check'),
                        }],
                        [{
                            'text': 'Назад к верификации',
                            'callback_data': 'main_withdraw',
                            'icon_custom_emoji_id': icon_id('arrow_left'),
                        }],
                    ]
                },
            )
        return
    items = resp.get('result', {}).get('items', [])
    if not items or str(items[0].get('status', 'active')) != 'paid':
        await callback.answer('Оплата еще не подтверждена', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                uid,
                callback.message.chat.id,
                icon_key='clock',
                title='Оплата еще не подтверждена',
                body='Счет создан, но сеть пока не подтвердила платеж. Если вы уже оплатили, подождите немного и проверьте снова.',
                keyboard_raw={
                    'inline_keyboard': [
                        [{
                            'text': 'Проверить снова',
                            'callback_data': f'withdraw_verify_check:{payment_id}',
                            'icon_custom_emoji_id': icon_id('check'),
                        }],
                        [{
                            'text': 'Назад к верификации',
                            'callback_data': 'main_withdraw',
                            'icon_custom_emoji_id': icon_id('arrow_left'),
                        }],
                    ]
                },
            )
        return
    await db.update_payment(payment_id, status='approved', review_note='verification_fee_paid')
    await db.set_verification_status(uid, 'verified', 'paid')
    await db.add_user_event(uid, 'verification_approved', f'paid #{payment_id}')
    await callback.answer('Верификация активирована', show_alert=True)
    if callback.message:
        fee_usd, required_referrals, min_balance = await _verification_cfg(db)
        text, entities = withdraw_payload(True, fee_usd, required_referrals, min_balance)
        await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, withdraw_kb_raw(True, fee_usd))


@router.callback_query(F.data == 'withdraw_verify_referrals')
async def cb_withdraw_verify_referrals(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            title='Готовим панель приглашений',
            body='Собираем реферальный прогресс и персональную ссылку для приглашений.',
            icon_key='users',
        )
    _, required_referrals, min_balance = await _verification_cfg(db)
    qualified = await db.count_qualified_referrals(uid, float(min_balance))
    if qualified >= required_referrals:
        await db.set_verification_status(uid, 'verified', 'referrals')
    if callback.message:
        me = await callback.bot.me()
        ref_link = f'https://t.me/{me.username}?start=ref_{uid}'
        sent_any = await db.has_user_event_kind(uid, 'inline_invite_sent')
        before_txt = await db.get_setting('referrals_intro_before', 'Отправьте приглашения друзьям через кнопку ниже.')
        after_txt = await db.get_setting('referrals_intro_after', 'Отлично. Продолжайте приглашать друзей и проверяйте прогресс.')
        intro = after_txt if sent_any else before_txt
        text, entities = withdraw_referrals_payload(
            ref_link,
            min(qualified, required_referrals),
            required_referrals,
            min_balance,
            intro_text=intro,
        )
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            withdraw_referrals_kb_raw(f'invite_{uid}'),
        )


@router.callback_query(F.data == 'withdraw_create')
async def cb_withdraw_create(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    if callback.message:
        await render_notice_panel_raw(
            callback.bot,
            db,
            callback.from_user.id,
            callback.message.chat.id,
            icon_key='money_send',
            title='Вывод готовится к запуску',
            body='Модуль создания заявок на вывод сейчас находится в финальной доработке. Доступ откроется в следующем обновлении интерфейса.',
            keyboard_raw={'inline_keyboard': [[{
                'text': 'Назад к профилю',
                'callback_data': 'main_profile',
                'icon_custom_emoji_id': icon_id('arrow_left'),
            }]]},
        )


@router.callback_query(F.data == 'withdraw_why_info')
async def cb_withdraw_why_info(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    if not callback.message:
        return
    uid = callback.from_user.id
    tpl_id_raw = (await db.get_setting('withdraw_why_template_id', '')).strip()
    if not tpl_id_raw.isdigit():
        await dismiss_temp_messages(callback.bot, db, uid)
        await send_temp_message(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            'Информация пока не настроена. Обратитесь в поддержку.',
            important=False,
        )
        return
    tpl = await db.get_template(int(tpl_id_raw))
    if not tpl:
        await dismiss_temp_messages(callback.bot, db, uid)
        await send_temp_message(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            'Шаблон не найден. Обратитесь в поддержку.',
            important=False,
        )
        return
    try:
        await dismiss_temp_messages(callback.bot, db, uid)
        sent = await callback.bot.copy_message(
            chat_id=callback.message.chat.id,
            from_chat_id=int(tpl['source_chat_id']),
            message_id=int(tpl['source_message_id']),
        )
        ui = await db.get_ui_state(uid)
        current_seq = int(ui.get('action_seq', 0))
        await db.add_temp_message(
            tg_id=uid,
            chat_id=callback.message.chat.id,
            message_id=sent.message_id,
            current_action_seq=current_seq,
            ttl_actions=3,
            important=False,
        )
    except Exception:
        await send_temp_message(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            'Не удалось показать информацию. Попробуйте еще раз.',
            important=False,
        )


@router.callback_query(F.data.startswith('main_profile_card'))
async def cb_profile_card(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    await callback.answer('Генерирую карту...')
    row = await db.get_user(user.id)
    if not row:
        return
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            title='Генерируем профиль-карту',
            body='Собираем визуал профиля, загружаем аватар и рендерим карточку в фирменном стиле.',
            icon_key='media',
        )
    currency = await db.get_user_currency(user.id) or 'USD'
    balance = float(row.get('balance', 0))
    profit_usd = max(0.0, balance * 0.2)
    local_profit = _fmt_local(_currency_convert_usd(profit_usd, currency), currency)
    theme = 'classic'
    if callback.data and ':' in callback.data:
        _, raw_theme = callback.data.split(':', 1)
        if raw_theme in {'classic', 'neon'}:
            theme = raw_theme
    avatar_bytes = await _load_user_avatar_bytes(callback.bot, user.id)
    card_path = generate_profile_card(
        tg_id=user.id,
        name=row.get('first_name') or (user.first_name or 'User'),
        balance_usd=balance,
        profit_usd=profit_usd,
        local_profit=local_profit,
        currency=currency,
        local_amount=_currency_convert_usd(profit_usd, currency),
        avatar_bytes=avatar_bytes,
        theme=theme,
        active=bool(int(row.get('search_active', 0))),
    )
    if not card_path:
        await callback.answer('Не удалось сгенерировать карту', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Карта не создана',
                body='Не удалось собрать профиль-карту прямо сейчас. Попробуйте повторить действие через секунду.',
                keyboard_raw={'inline_keyboard': [[{
                    'text': 'Назад к профилю',
                    'callback_data': 'main_profile',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }]]},
            )
        return
    if callback.message:
        await send_temp_photo(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            FSInputFile(str(card_path)),
            caption='Профиль-карта готова.',
            important=False,
        )
        text, entities = profile_payload(
            first_name=row.get('first_name') or 'User',
            tg_id=int(row['tg_id']),
            balance=balance,
            search_status='активен' if int(row.get('search_active', 0)) == 1 else 'не активен',
            currency=currency,
        )
        await render_screen_raw(callback.bot, db, user.id, callback.message.chat.id, text, entities, {
            'inline_keyboard': [
                [
                    {
                        'text': 'Пополнить',
                        'callback_data': 'main_topup',
                        'icon_custom_emoji_id': icon_id('card'),
                    },
                    {
                        'text': 'Вывод',
                        'callback_data': 'main_withdraw',
                        'icon_custom_emoji_id': icon_id('money_send'),
                    },
                ],
                [{
                    'text': 'Назад',
                    'callback_data': 'main_home',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }],
            ]
        }, image_path=card_path)
    await db.add_user_event(user.id, 'profile_card', 'generated profile card')


@router.callback_query(F.data == 'main_deals')
async def cb_deals(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        filter_key = 'all'
        page = 0
        page_size = 6
        all_rows = _mock_deals_for_user(uid)
        filtered = _apply_deals_filter(all_rows, filter_key)
        total = len(filtered)
        page_rows = filtered[page * page_size:(page + 1) * page_size]
        text, entities = deals_payload(page_rows, 'Все', page, total, page_size)
        has_prev = page > 0
        has_next = (page + 1) * page_size < total
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            deals_kb_raw(filter_key, page, has_prev, has_next),
        )
    await refresh_inactivity(db, uid)


@router.callback_query(F.data.startswith('deals_filter:'))
async def cb_deals_filter(callback: CallbackQuery, db: Database) -> None:
    uid = callback.from_user.id
    filter_key = str(callback.data).split(':', 1)[1]
    await callback.answer()
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        page = 0
        page_size = 6
        all_rows = _mock_deals_for_user(uid)
        filtered = _apply_deals_filter(all_rows, filter_key)
        total = len(filtered)
        page_rows = filtered[0:page_size]
        labels = {'all': 'Все', 'win': 'Плюс', 'loss': 'Минус', 'today': 'Сегодня'}
        text, entities = deals_payload(page_rows, labels.get(filter_key, 'Все'), page, total, page_size)
        has_next = page_size < total
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            deals_kb_raw(filter_key, page, False, has_next),
        )


@router.callback_query(F.data.startswith('deals_page:'))
async def cb_deals_page(callback: CallbackQuery, db: Database) -> None:
    uid = callback.from_user.id
    _, filter_key, page_raw = str(callback.data).split(':', 2)
    page = max(0, int(page_raw))
    await callback.answer()
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        page_size = 6
        all_rows = _mock_deals_for_user(uid)
        filtered = _apply_deals_filter(all_rows, filter_key)
        total = len(filtered)
        start = page * page_size
        page_rows = filtered[start:start + page_size]
        labels = {'all': 'Все', 'win': 'Плюс', 'loss': 'Минус', 'today': 'Сегодня'}
        text, entities = deals_payload(page_rows, labels.get(filter_key, 'Все'), page, total, page_size)
        has_prev = page > 0
        has_next = (page + 1) * page_size < total
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            deals_kb_raw(filter_key, page, has_prev, has_next),
        )


@router.callback_query(F.data == 'main_search')
async def cb_search(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    user = callback.from_user
    await callback.answer()
    await state.clear()

    row = await db.get_user(user.id)
    if not row or int(row['accepted_terms']) != 1:
        if callback.message:
            text, entities = _prompt_payload('warning', 'Регистрация', 'Сначала завершите регистрацию через /start')
            await send_temp_message(callback.bot, db, user.id, callback.message.chat.id, text, entities)
        return

    await cleanup_old_temp(callback.bot, db, user.id)
    if callback.message:
        prefs = await db.get_search_prefs(user.id)
        active = bool(int(row['search_active']))
        text, entities = search_screen_payload(active=active, prefs=prefs)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            search_hub_kb_raw(active),
        )
    await refresh_inactivity(db, user.id)


@router.callback_query(F.data == 'search_start')
async def cb_search_start(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    maintenance = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    if maintenance:
        await callback.answer('Сервис в режиме техобслуживания', show_alert=True)
        return
    await callback.answer('Сканирование включено')
    await cleanup_old_temp(callback.bot, db, user.id)
    await db.set_search_active(user.id, True)
    await db.add_user_event(user.id, 'search_started', 'search enabled')
    await db.cancel_pending_by_kind(user.id, 'search_signal')

    delay = int(await db.get_setting('search_alert_delay_sec', '90'))
    template_id = (await db.get_setting('search_template_id', '')).strip()
    payload = {'template_id': int(template_id)} if template_id.isdigit() else {}
    await db.schedule_message(user.id, 'search_signal', delay, payload)

    if callback.message:
        prefs = await db.get_search_prefs(user.id)
        text, entities = search_screen_payload(active=True, prefs=prefs)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            search_hub_kb_raw(True),
        )


@router.callback_query(F.data == 'search_stop')
async def cb_search_stop(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    await callback.answer('Сканирование остановлено')
    await cleanup_old_temp(callback.bot, db, user.id)
    await db.set_search_active(user.id, False)
    await db.add_user_event(user.id, 'search_stopped', 'search disabled')
    await db.cancel_pending_by_kind(user.id, 'search_signal')
    if callback.message:
        prefs = await db.get_search_prefs(user.id)
        text, entities = search_screen_payload(active=False, prefs=prefs)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            search_hub_kb_raw(False),
        )


@router.callback_query(F.data == 'search_params')
async def cb_search_params(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    row = await db.get_user(user.id)
    if row and int(row.get('search_active', 0)) == 1:
        await callback.answer(
            'Сначала остановите сканер, чтобы изменить параметры.',
            show_alert=True,
        )
        return

    await callback.answer()
    await cleanup_old_temp(callback.bot, db, user.id)
    if callback.message:
        prefs = await db.get_search_prefs(user.id)
        text, entities = search_params_payload(prefs=prefs)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            search_params_kb_raw(prefs),
        )


def _cycle_value(current: str, values: list[str]) -> str:
    if current not in values:
        return values[0]
    idx = values.index(current)
    return values[(idx + 1) % len(values)]


def _parse_amount(raw: str) -> float | None:
    try:
        value = float(raw.replace(',', '.').strip())
    except Exception:
        return None
    if value <= 0:
        return None
    return round(value, 2)


def _mock_deals_for_user(tg_id: int) -> list[dict]:
    base = [
        {'pair': 'BTC/USDT', 'pnl_val': 4.8, 'time': '14:32', 'day': 'today'},
        {'pair': 'SOL/USDT', 'pnl_val': 2.1, 'time': '13:10', 'day': 'today'},
        {'pair': 'ETH/USDT', 'pnl_val': -1.2, 'time': '11:47', 'day': 'today'},
        {'pair': 'XRP/USDT', 'pnl_val': 3.4, 'time': '10:22', 'day': 'today'},
        {'pair': 'DOGE/USDT', 'pnl_val': -0.8, 'time': '19:06', 'day': 'prev'},
        {'pair': 'ADA/USDT', 'pnl_val': 1.6, 'time': '18:41', 'day': 'prev'},
        {'pair': 'TON/USDT', 'pnl_val': 5.2, 'time': '17:30', 'day': 'prev'},
        {'pair': 'AVAX/USDT', 'pnl_val': -2.4, 'time': '16:58', 'day': 'prev'},
        {'pair': 'NEAR/USDT', 'pnl_val': 2.9, 'time': '15:40', 'day': 'prev'},
        {'pair': 'LINK/USDT', 'pnl_val': -0.4, 'time': '15:08', 'day': 'prev'},
        {'pair': 'ARB/USDT', 'pnl_val': 1.1, 'time': '13:52', 'day': 'prev'},
        {'pair': 'OP/USDT', 'pnl_val': 3.7, 'time': '12:11', 'day': 'prev'},
    ]
    shift = tg_id % len(base)
    rotated = base[shift:] + base[:shift]
    for row in rotated:
        sign = '+' if row['pnl_val'] >= 0 else ''
        row['pnl'] = f'{sign}{row["pnl_val"]:.1f}%'
    return rotated


def _apply_deals_filter(rows: list[dict], filter_key: str) -> list[dict]:
    if filter_key == 'win':
        return [x for x in rows if float(x['pnl_val']) > 0]
    if filter_key == 'loss':
        return [x for x in rows if float(x['pnl_val']) < 0]
    if filter_key == 'today':
        return [x for x in rows if x.get('day') == 'today']
    return rows


def _currency_convert_usd(amount_usd: float, target: str) -> float:
    rates = {'USD': 1.0, 'EUR': 0.92, 'RUB': 100.0, 'UAH': 39.0}
    return amount_usd * rates.get(target.upper(), 1.0)


def _fmt_local(value: float, currency: str) -> str:
    cur = currency.upper()
    if cur == 'RUB':
        return f"{value:,.0f}₽".replace(',', '.')
    if cur == 'EUR':
        return f"{value:,.2f} €".replace(',', ' ')
    if cur == 'UAH':
        return f"{value:,.0f}₴".replace(',', ' ')
    return f"{value:,.2f}$".replace(',', ' ')


async def _load_user_avatar_bytes(bot: Bot, tg_id: int) -> bytes | None:
    try:
        photos = await bot.get_user_profile_photos(user_id=tg_id, limit=1)
        if not photos.total_count or not photos.photos:
            return None
        if not photos.photos or not photos.photos[0]:
            return None
        file_id = photos.photos[0][-1].file_id
        file = await bot.get_file(file_id)
        if not file.file_path:
            return None
        url = f'https://api.telegram.org/file/bot{bot.token}/{file.file_path}'
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return None
                return await resp.read()
    except Exception:
        return None


@router.callback_query(F.data.in_({'search_pref_risk', 'search_pref_target', 'search_pref_window', 'search_pref_exchanges'}))
async def cb_search_prefs(callback: CallbackQuery, db: Database) -> None:
    user = callback.from_user
    await callback.answer('Параметр обновлен')
    await cleanup_old_temp(callback.bot, db, user.id)
    prefs = await db.get_search_prefs(user.id)
    key = callback.data
    if key == 'search_pref_risk':
        new_val = _cycle_value(str(prefs.get('risk_mode', 'balanced')), ['conservative', 'balanced', 'aggressive'])
        await db.update_search_pref(user.id, 'risk_mode', new_val)
    elif key == 'search_pref_target':
        new_val = _cycle_value(str(prefs.get('target_profile', 'x2.5-x4.0')), ['x1.8-x2.5', 'x2.5-x4.0', 'x4.0-x6.0'])
        await db.update_search_pref(user.id, 'target_profile', new_val)
    elif key == 'search_pref_window':
        current = int(prefs.get('scan_window_sec', 30))
        next_val = {15: 30, 30: 60, 60: 15}.get(current, 30)
        await db.update_search_pref(user.id, 'scan_window_sec', next_val)
    elif key == 'search_pref_exchanges':
        new_val = _cycle_value(str(prefs.get('exchanges_mode', 'top3')), ['top3', 'top5', 'all'])
        await db.update_search_pref(user.id, 'exchanges_mode', new_val)

    row = await db.get_user(user.id)
    if callback.message and row:
        prefs = await db.get_search_prefs(user.id)
        text, entities = search_params_payload(prefs=prefs)
        await render_screen_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            text,
            entities,
            search_params_kb_raw(prefs),
        )


@router.callback_query(F.data == 'main_topup')
async def cb_topup(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        text, entities = topup_payload()
        await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, topup_hub_kb_raw())
    await refresh_inactivity(db, uid)


@router.callback_query(F.data == 'topup_crypto')
async def cb_topup_crypto(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        text, entities = topup_crypto_payload()
        await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, topup_crypto_assets_kb_raw())
    await refresh_inactivity(db, uid)


@router.callback_query(F.data.startswith('topup_crypto_asset:'))
async def cb_topup_crypto_asset(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    asset = str(callback.data).split(':', 1)[1]
    await callback.answer()
    await state.set_state(PaymentStates.waiting_crypto_amount)
    await state.update_data(crypto_asset=asset)
    if callback.message:
        await dismiss_temp_messages(callback.bot, db, callback.from_user.id)
        await render_flow_prompt_raw(
            callback.bot,
            db,
            callback.from_user.id,
            callback.message.chat.id,
            icon_key='money',
            title=f'Пополнение через {asset}',
            body=f'Введите сумму пополнения в {asset}.\n\nПример: 50',
            back_target='topup',
            waiting_text='Ожидаем сумму',
        )


@router.message(PaymentStates.waiting_crypto_amount)
async def crypto_amount_input(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user:
        return
    amount = _parse_amount(message.text or '')
    if amount is None:
        data = await state.get_data()
        asset = str(data.get('crypto_asset', 'USDT'))
        await render_flow_prompt_raw(
            message.bot,
            db,
            user.id,
            message.chat.id,
            icon_key='warning',
            title='Сумма не распознана',
            body=f'Введите корректную сумму пополнения в {asset}.\n\nПример: 50',
            back_target='topup',
            waiting_text='Ожидаем корректную сумму',
        )
        return

    await cleanup_user_input_message(message)
    data = await state.get_data()
    asset = str(data.get('crypto_asset', 'USDT'))
    token = await db.get_setting('cryptobot_token', '')
    if not token:
        await state.clear()
        await dismiss_temp_messages(message.bot, db, user.id)
        await render_notice_panel_raw(
            message.bot,
            db,
            user.id,
            message.chat.id,
            icon_key='warning',
            title='CryptoBot недоступен',
            body='Платежный шлюз пока не настроен. Откройте другой способ пополнения или обратитесь в поддержку.',
            keyboard_raw=topup_hub_kb_raw(),
        )
        return

    await render_loading_panel_raw_detailed(
        message.bot,
        db,
        user.id,
        message.chat.id,
        title='Создаем защищенный счет',
        body=f'Готовим ссылку на оплату {amount:.2f} {asset} и синхронизируем платежные данные.',
        icon_key='money_send',
    )
    resp = await _cryptobot_api(
        'createInvoice',
        token,
        {
            'asset': asset,
            'amount': f'{amount:.2f}',
            'description': f'Skadi top-up {user.id}',
        },
    )
    if not resp.get('ok'):
        await state.clear()
        await dismiss_temp_messages(message.bot, db, user.id)
        await render_notice_panel_raw(
            message.bot,
            db,
            user.id,
            message.chat.id,
            icon_key='warning',
            title='Счет не создан',
            body='Платежный шлюз не смог создать счет. Попробуйте еще раз через пару секунд.',
            keyboard_raw=topup_hub_kb_raw(),
        )
        return

    result = resp.get('result', {})
    invoice_id = str(result.get('invoice_id', ''))
    pay_url = str(result.get('pay_url', ''))
    payment_id = await db.create_payment(
        tg_id=user.id,
        method='cryptobot',
        currency=asset,
        amount=amount,
        status='awaiting_payment',
        crypto_asset=asset,
        crypto_invoice_id=invoice_id,
        crypto_pay_url=pay_url,
    )
    await db.add_user_event(user.id, 'payment_created', f'cryptobot #{payment_id} {amount:.2f} {asset}')
    await state.clear()

    text, entities = topup_crypto_invoice_payload(asset=asset, amount=amount, pay_url=pay_url)
    await render_screen_raw(message.bot, db, user.id, message.chat.id, text, entities, payment_check_kb_raw(payment_id))
    await refresh_inactivity(db, user.id)


@router.callback_query(F.data.startswith('topup_check_crypto:'))
async def cb_check_crypto(callback: CallbackQuery, db: Database) -> None:
    await callback.answer('Проверяю оплату...')
    user = callback.from_user
    if callback.message:
        await render_loading_panel_raw_detailed(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            title='Проверяем оплату',
            body='Сверяем состояние счета в платежной сети и обновляем ваш баланс.',
            icon_key='check',
        )
    payment_id = int(str(callback.data).split(':', 1)[1])
    payment = await db.get_payment(payment_id)
    if not payment or int(payment['tg_id']) != user.id:
        await callback.answer('Платеж не найден', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Платеж не найден',
                body='Не удалось найти счет для проверки. Откройте историю платежей или создайте новый счет.',
                keyboard_raw=topup_hub_kb_raw(),
            )
        return
    if payment.get('status') == 'approved':
        await callback.answer('Платеж уже зачислен', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='check',
                title='Платеж уже зачислен',
                body=f"Счет #{payment_id} уже подтвержден. Баланс ранее был пополнен на {float(payment['amount']):.2f} {payment['currency']}.",
                keyboard_raw=topup_hub_kb_raw(),
            )
        return
    token = await db.get_setting('cryptobot_token', '')
    invoice_id = str(payment.get('crypto_invoice_id') or '')
    if not token or not invoice_id:
        await callback.answer('Проверка недоступна', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Проверка недоступна',
                body='Не хватает платежных данных для проверки этого счета. Создайте новый счет или обратитесь в поддержку.',
                keyboard_raw=topup_hub_kb_raw(),
            )
        return

    resp = await _cryptobot_api('getInvoices', token, {'invoice_ids': invoice_id})
    if not resp.get('ok'):
        await callback.answer('Ошибка проверки. Попробуйте позже.', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Сеть не ответила',
                body='Пока не удалось проверить счет в платежной сети. Повторите попытку чуть позже.',
                keyboard_raw=payment_check_kb_raw(payment_id),
            )
        return
    items = resp.get('result', {}).get('items', [])
    if not items:
        await callback.answer('Счёт не найден', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='warning',
                title='Счет не найден',
                body='Платежный сервис не вернул этот счет. Лучше создать новый и повторить оплату.',
                keyboard_raw=topup_hub_kb_raw(),
            )
        return
    status = str(items[0].get('status', 'active'))
    if status != 'paid':
        await callback.answer('Оплата еще не подтверждена', show_alert=True)
        if callback.message:
            await render_notice_panel_raw(
                callback.bot,
                db,
                user.id,
                callback.message.chat.id,
                icon_key='clock',
                title='Оплата еще не подтверждена',
                body='Счет существует, но платеж пока не зафиксирован сетью. Если вы уже оплатили, подождите немного и проверьте снова.',
                keyboard_raw=payment_check_kb_raw(payment_id),
            )
        return

    await db.update_payment(payment_id, status='approved')
    await db.add_balance(user.id, float(payment['amount']))
    if callback.message:
        await callback.answer('Оплата подтверждена', show_alert=True)
        await render_notice_panel_raw(
            callback.bot,
            db,
            user.id,
            callback.message.chat.id,
            icon_key='check',
            title='Баланс пополнен',
            body=f"Платеж #{payment_id} подтвержден.\n\nНа баланс зачислено: {float(payment['amount']):.2f} {payment['currency']}.",
            keyboard_raw=topup_hub_kb_raw(),
        )


@router.callback_query(F.data == 'topup_manual')
async def cb_topup_manual(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        text, entities = topup_manual_payload()
        await render_screen_raw(callback.bot, db, uid, callback.message.chat.id, text, entities, topup_manual_currency_kb_raw())
    await refresh_inactivity(db, uid)


@router.callback_query(F.data.startswith('topup_manual_currency:'))
async def cb_topup_manual_currency(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    currency = str(callback.data).split(':', 1)[1]
    await callback.answer()
    await state.set_state(PaymentStates.waiting_manual_amount)
    await state.update_data(manual_currency=currency)
    if callback.message:
        await dismiss_temp_messages(callback.bot, db, callback.from_user.id)
        await render_flow_prompt_raw(
            callback.bot,
            db,
            callback.from_user.id,
            callback.message.chat.id,
            icon_key='wallet',
            title=f'Ручное пополнение в {currency}',
            body=f'Введите сумму пополнения в {currency}.\n\nПосле этого бот попросит загрузить чек.',
            back_target='topup',
            waiting_text='Ожидаем сумму',
        )


@router.message(PaymentStates.waiting_manual_amount)
async def manual_amount_input(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if not user:
        return
    amount = _parse_amount(message.text or '')
    if amount is None:
        data = await state.get_data()
        currency = str(data.get('manual_currency', 'RUB'))
        await render_flow_prompt_raw(
            message.bot,
            db,
            user.id,
            message.chat.id,
            icon_key='warning',
            title='Сумма не распознана',
            body=f'Введите корректную сумму пополнения в {currency}.\n\nПример: 100',
            back_target='topup',
            waiting_text='Ожидаем корректную сумму',
        )
        return
    await cleanup_user_input_message(message)
    data = await state.get_data()
    currency = str(data.get('manual_currency', 'RUB'))
    payment_id = await db.create_payment(
        tg_id=user.id,
        method='manual',
        currency=currency,
        amount=amount,
        status='pending_receipt',
    )
    await state.set_state(PaymentStates.waiting_manual_receipt)
    await state.update_data(payment_id=payment_id, manual_currency=currency, manual_amount=amount)
    await render_flow_prompt_raw(
        message.bot,
        db,
        user.id,
        message.chat.id,
        icon_key='check',
        title='Загрузите чек',
        body=f'Сумма заявки: {amount:.2f} {currency}.\n\nТеперь отправьте чек фотографией или документом.',
        back_target='topup',
        waiting_text='Ожидаем чек',
    )


@router.message(PaymentStates.waiting_manual_receipt, F.photo)
async def manual_receipt_photo(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    await _handle_manual_receipt(message, state, db, admin_ids)


@router.message(PaymentStates.waiting_manual_receipt, F.document)
async def manual_receipt_doc(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    await _handle_manual_receipt(message, state, db, admin_ids)


@router.message(PaymentStates.waiting_manual_receipt)
async def manual_receipt_invalid(message: Message, db: Database) -> None:
    user = message.from_user
    if not user:
        return
    await render_flow_prompt_raw(
        message.bot,
        db,
        user.id,
        message.chat.id,
        icon_key='warning',
        title='Нужен файл',
        body='Отправьте чек фотографией или документом. Текстовое сообщение здесь не подойдет.',
        back_target='topup',
        waiting_text='Ожидаем файл',
    )


async def _handle_manual_receipt(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user:
        return
    data = await state.get_data()
    payment_id = int(data.get('payment_id', 0))
    if payment_id <= 0:
        await state.clear()
        return

    file_id = ''
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document:
        file_id = message.document.file_id
    if not file_id:
        await render_flow_prompt_raw(
            message.bot,
            db,
            user.id,
            message.chat.id,
            icon_key='warning',
            title='Файл не распознан',
            body='Не удалось прочитать вложение. Попробуйте отправить чек еще раз как фото или документ.',
            back_target='topup',
            waiting_text='Ожидаем новый файл',
        )
        return

    await cleanup_user_input_message(message)
    await db.update_payment(payment_id, status='pending_review', receipt_file_id=file_id)
    await db.add_user_event(user.id, 'payment_submitted', f'manual #{payment_id}')
    payment = await db.get_payment(payment_id)
    await state.clear()
    if not payment:
        return

    await dismiss_temp_messages(message.bot, db, user.id)
    await render_notice_panel_raw(
        message.bot,
        db,
        user.id,
        message.chat.id,
        icon_key='check',
        title='Заявка отправлена',
        body=f'Чек принят.\n\nЗаявка #{payment_id} передана на ручную проверку администратором.',
        keyboard_raw=topup_hub_kb_raw(),
    )

    admin_text = (
        f'Новая заявка на пополнение #{payment_id}\n'
        f'User ID: {user.id}\n'
        f'Сумма: {float(payment["amount"]):.2f} {payment["currency"]}\n'
        f'Метод: ручное пополнение'
    )
    for admin_id in admin_ids:
        try:
            await message.bot.send_message(admin_id, admin_text, reply_markup=admin_payment_review_kb(payment_id))
            await message.copy_to(admin_id)
        except Exception:
            pass


@router.callback_query(F.data == 'topup_history')
async def cb_topup_history(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        status = 'all'
        page = 0
        page_size = 6
        rows, total = await db.list_user_payments_page(uid, status=status, page=page, page_size=page_size)
        text, entities = topup_history_payload(rows, 'Все', page, total, page_size)
        has_next = page_size < total
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            topup_history_kb_raw(status, page, False, has_next),
        )


@router.callback_query(F.data.startswith('topup_history_filter:'))
async def cb_topup_history_filter(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    status = str(callback.data).split(':', 1)[1]
    page = 0
    page_size = 6
    rows, total = await db.list_user_payments_page(uid, status=status, page=page, page_size=page_size)
    labels = {
        'all': 'Все',
        'approved': 'Зачислен',
        'pending_review': 'Проверка',
        'awaiting_payment': 'Ожидает',
        'rejected': 'Отклонен',
    }
    if callback.message:
        text, entities = topup_history_payload(rows, labels.get(status, 'Все'), page, total, page_size)
        has_next = page_size < total
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            topup_history_kb_raw(status, page, False, has_next),
        )


@router.callback_query(F.data.startswith('topup_history_page:'))
async def cb_topup_history_page(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    _, status, page_raw = str(callback.data).split(':', 2)
    page = max(0, int(page_raw))
    page_size = 6
    rows, total = await db.list_user_payments_page(uid, status=status, page=page, page_size=page_size)
    labels = {
        'all': 'Все',
        'approved': 'Зачислен',
        'pending_review': 'Проверка',
        'awaiting_payment': 'Ожидает',
        'rejected': 'Отклонен',
    }
    has_prev = page > 0
    has_next = (page + 1) * page_size < total
    if callback.message:
        text, entities = topup_history_payload(rows, labels.get(status, 'Все'), page, total, page_size)
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            topup_history_kb_raw(status, page, has_prev, has_next),
        )


@router.callback_query(F.data == 'admin_payments')
async def admin_payments(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    items = await db.list_pending_manual_payments(limit=20)
    if not callback.message:
        return
    if not items:
        text, entities = _prompt_payload('check', 'Очередь платежей', 'Очередь платежей пуста. Новые заявки появятся здесь.')
        await send_temp_message(callback.bot, db, callback.from_user.id, callback.message.chat.id, text, entities, reply_markup=state_back_kb('admin'))
        return
    text = (
        'Очередь ручных платежей\n'
        f'Всего на проверке: {len(items)}\n\n'
        'Нажмите на заявку для детального просмотра.'
    )
    await callback.message.answer(text, reply_markup=admin_payments_queue_kb(items))


@router.callback_query(F.data.startswith('admin_pay_open:'))
async def admin_pay_open(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    payment_id = int(str(callback.data).split(':', 1)[1])
    payment = await db.get_payment(payment_id)
    if not payment:
        await callback.answer('Платеж не найден', show_alert=True)
        return
    await callback.answer()
    status = str(payment.get('status', 'pending'))
    status_human = {
        'pending': 'Ожидает',
        'pending_review': 'На проверке',
        'approved': 'Зачислено',
        'rejected': 'Отклонен',
        'awaiting_payment': 'Ожидает оплаты',
    }.get(status, status)
    review_note = str(payment.get('review_note') or '-')
    txt, entities = build_text_with_custom_emoji([
        ('wallet', f'Заявка #{payment_id}\n\n'),
        ('user', f' User ID: {int(payment["tg_id"])}\n'),
        ('card', f' Метод: {payment["method"]}\n'),
        ('money', f' Сумма: {float(payment["amount"]):.2f} {payment["currency"]}\n'),
        ('tag', f' Статус: {status_human}\n'),
        ('doc', f' Примечание: {review_note}\n'),
        ('clock', f' Создана: {str(payment.get("created_at", ""))[:19]}'),
    ])
    hdr = f'Заявка #{payment_id}'
    hdr_pos = txt.find(hdr)
    if hdr_pos >= 0:
        entities.append(
            MessageEntity(
                type='bold',
                offset=len(txt[:hdr_pos].encode('utf-16-le')) // 2,
                length=len(hdr.encode('utf-16-le')) // 2,
            )
        )
    if not callback.message:
        return
    await callback.message.answer(txt, entities=entities, parse_mode=None, reply_markup=admin_payment_review_kb(payment_id))
    receipt_file_id = str(payment.get('receipt_file_id') or '')
    if receipt_file_id:
        with contextlib.suppress(TelegramNetworkError):
            await callback.bot.send_photo(
                chat_id=callback.message.chat.id,
                photo=receipt_file_id,
                caption=f'Чек заявки #{payment_id}',
            )


@router.callback_query(F.data.startswith('admin_pay_approve:'))
async def admin_pay_approve(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    payment_id = int(str(callback.data).split(':', 1)[1])
    payment = await db.get_payment(payment_id)
    if not payment:
        await callback.answer('Платеж не найден', show_alert=True)
        return
    if payment['status'] == 'approved':
        await callback.answer('Уже подтверждено', show_alert=True)
        return
    await db.update_payment(payment_id, status='approved', reviewed_by=callback.from_user.id, review_note='approved')
    await db.add_balance(int(payment['tg_id']), float(payment['amount']))
    await db.add_user_event(
        int(payment['tg_id']),
        'payment_approved',
        f'#{payment_id} {float(payment["amount"]):.2f} {payment["currency"]}',
    )
    await callback.answer('Зачислено')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
    try:
        text, entities = build_text_with_custom_emoji([
            ('check', 'Пополнение подтверждено\n'),
            (None, f'Заявка #{payment_id} одобрена. Зачислено: {float(payment["amount"]):.2f} {payment["currency"]}.'),
        ])
        pos = text.find('Пополнение подтверждено')
        if pos >= 0:
            entities.append(
                MessageEntity(
                    type='bold',
                    offset=len(text[:pos].encode('utf-16-le')) // 2,
                    length=len('Пополнение подтверждено'.encode('utf-16-le')) // 2,
                )
            )
        await callback.bot.send_message(
            int(payment['tg_id']),
            text=text,
            entities=entities,
            parse_mode=None,
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith('admin_pay_reject:'))
async def admin_pay_reject(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    payment_id = int(str(callback.data).split(':', 1)[1])
    payment = await db.get_payment(payment_id)
    if not payment:
        await callback.answer('Платеж не найден', show_alert=True)
        return
    await db.update_payment(payment_id, status='rejected', reviewed_by=callback.from_user.id, review_note='rejected')
    await db.add_user_event(int(payment['tg_id']), 'payment_rejected', f'#{payment_id}')
    await callback.answer('Отклонено')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
    try:
        text, entities = build_text_with_custom_emoji([
            ('warning', 'Пополнение отклонено\n'),
            (None, f'Заявка #{payment_id} отклонена. Проверьте реквизиты и отправьте новый чек.'),
        ])
        pos = text.find('Пополнение отклонено')
        if pos >= 0:
            entities.append(
                MessageEntity(
                    type='bold',
                    offset=len(text[:pos].encode('utf-16-le')) // 2,
                    length=len('Пополнение отклонено'.encode('utf-16-le')) // 2,
                )
            )
        await callback.bot.send_message(
            int(payment['tg_id']),
            text=text,
            entities=entities,
            parse_mode=None,
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith('admin_pay_reject_r:'))
async def admin_pay_reject_reason(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    _, payment_raw, reason_code = str(callback.data).split(':', 2)
    payment_id = int(payment_raw)
    payment = await db.get_payment(payment_id)
    if not payment:
        await callback.answer('Платеж не найден', show_alert=True)
        return
    reason_map = {
        'receipt': 'Чек не читается или не содержит нужных данных.',
        'amount': 'Сумма в чеке не совпадает с заявкой.',
        'duplicate': 'Платеж уже использован в другой заявке.',
    }
    reason = reason_map.get(reason_code, 'Платеж отклонен.')
    await db.update_payment(
        payment_id,
        status='rejected',
        reviewed_by=callback.from_user.id,
        review_note=reason,
    )
    await db.add_user_event(int(payment['tg_id']), 'payment_rejected', f'#{payment_id}: {reason_code}')
    await callback.answer('Отклонено')
    if callback.message:
        with contextlib.suppress(TelegramNetworkError):
            await callback.message.edit_reply_markup(reply_markup=None)
    with contextlib.suppress(TelegramNetworkError):
        text, entities = build_text_with_custom_emoji([
            ('warning', 'Пополнение отклонено\n'),
            (None, f'Заявка #{payment_id} отклонена.\nПричина: {reason}'),
        ])
        pos = text.find('Пополнение отклонено')
        if pos >= 0:
            entities.append(
                MessageEntity(
                    type='bold',
                    offset=len(text[:pos].encode('utf-16-le')) // 2,
                    length=len('Пополнение отклонено'.encode('utf-16-le')) // 2,
                )
            )
        await callback.bot.send_message(
            int(payment['tg_id']),
            text=text,
            entities=entities,
            parse_mode=None,
        )


@router.callback_query(F.data == 'main_settings')
async def cb_settings(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        currency = await db.get_user_currency(uid) or 'USD'
        text, entities = settings_payload(currency)
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            settings_kb_raw(currency),
        )
    await refresh_inactivity(db, uid)


@router.callback_query(F.data == 'settings_currency')
async def cb_settings_currency(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        currency = await db.get_user_currency(uid) or 'USD'
        text, entities = settings_currency_payload(currency)
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            settings_currency_kb_raw(currency),
        )
    await refresh_inactivity(db, uid)


@router.callback_query(F.data.startswith('settings_currency_set:'))
async def cb_settings_currency_set(callback: CallbackQuery, db: Database) -> None:
    uid = callback.from_user.id
    currency = str(callback.data).split(':', 1)[1].upper()
    if currency not in {'USD', 'EUR', 'RUB', 'UAH'}:
        await callback.answer('Неверная валюта', show_alert=True)
        return
    await db.set_user_currency(uid, currency)
    await db.add_user_event(uid, 'settings_currency_set', currency)
    await callback.answer('Валюта обновлена')
    if callback.message:
        text, entities = settings_currency_payload(currency)
        await render_screen_raw(
            callback.bot,
            db,
            uid,
            callback.message.chat.id,
            text,
            entities,
            settings_currency_kb_raw(currency),
        )
    await refresh_inactivity(db, uid)


@router.callback_query(F.data == 'main_support')
async def cb_support(callback: CallbackQuery, db: Database, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    uid = callback.from_user.id
    await cleanup_old_temp(callback.bot, db, uid)
    if callback.message:
        support_username = await db.get_setting('support_username', '@your_support_handle')
        text, entities = support_payload(support_username)
        await render_screen(callback.bot, db, uid, callback.message.chat.id, text, entities, support_kb())
    await refresh_inactivity(db, uid)


@router.inline_query()
async def inline_invites(query: InlineQuery, db: Database) -> None:
    raw = (query.query or '').strip()
    inviter = query.from_user.id
    if raw.startswith('invite_') and raw[7:].isdigit():
        inviter = int(raw[7:])

    me = await query.bot.me()
    ref_link = f'https://t.me/{me.username}?start=ref_{inviter}'
    title = await db.get_setting('inline_invite_title', 'Приглашение в Skadi')
    description = await db.get_setting('inline_invite_description', 'Отправить приглашение другу')
    text_tpl = await db.get_setting('inline_invite_text', '')
    if not text_tpl:
        text_tpl = '✅ Попробуй наш сервис бесплатно на 3 дня!\n🚀 Быстрое подключение\n🔒 Безопасный доступ'
    text = text_tpl.replace('{ref_link}', ref_link)
    btn_text = await db.get_setting('inline_invite_button_text', '🎁 Бесплатный доступ')
    btn_url_tpl = await db.get_setting('inline_invite_button_url', '{ref_link}')
    btn_url = (btn_url_tpl or '{ref_link}').replace('{ref_link}', ref_link)
    reply_markup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=btn_text, url=btn_url)]]
    )
    photo_file_id = (await db.get_setting('inline_invite_photo_file_id', '')).strip()

    if photo_file_id:
        result = InlineQueryResultCachedPhoto(
            id=str(uuid.uuid4()),
            photo_file_id=photo_file_id,
            title=title,
            description=description,
            caption=text,
            parse_mode='HTML',
            reply_markup=reply_markup,
        )
    else:
        result = InlineQueryResultArticle(
            id=str(uuid.uuid4()),
            title=title,
            description=description,
            input_message_content=InputTextMessageContent(
                message_text=text,
                parse_mode='HTML',
                disable_web_page_preview=True,
            ),
            reply_markup=reply_markup,
        )
    await query.answer([result], cache_time=1, is_personal=True)


@router.chosen_inline_result()
async def chosen_inline_invite(chosen: ChosenInlineResult, db: Database) -> None:
    query_raw = (chosen.query or '').strip()
    if query_raw.startswith('invite_'):
        await db.add_user_event(chosen.from_user.id, 'inline_invite_sent', query_raw)


@router.message(Command('admin'))
async def admin_entry(message: Message, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        await message.answer('Недостаточно прав.')
        return

    await refresh_inactivity(db, user.id)
    text, entities = _admin_panel_payload()
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_kb())


@router.callback_query(F.data == 'admin_status')
async def admin_status(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    user = callback.from_user
    if not is_admin_id(admin_ids, user.id):
        await callback.answer('Нет прав', show_alert=True)
        return

    await callback.answer()
    stats = await db.stats()
    pay = await db.payment_stats()
    active_search = await db.count_search_active_users()
    maintenance = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    registration_enabled = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    signal_mode = await db.get_setting('signal_mode', 'balanced')
    delays = {
        'onboarding_delay_sec': await db.get_setting('onboarding_delay_sec', '120'),
        'search_alert_delay_sec': await db.get_setting('search_alert_delay_sec', '90'),
        'inactivity_delay_sec': await db.get_setting('inactivity_delay_sec', '3600'),
    }
    if callback.message:
        text, entities = build_text_with_custom_emoji([
            ('desktop', 'Статус системы\n\n'),
            ('user', f' Всего: {stats["users"]}\n'),
            ('check', f' Приняли условия: {stats["accepted"]}\n'),
            ('search', f' Поиск активен: {active_search}\n\n'),
            ('wallet', f' Всего заявок: {int(pay["total"])}\n'),
            ('clock', f' На проверке: {int(pay["pending_review"])}\n'),
            ('money', f' Зачислено: {pay["approved_volume"]:.2f}$\n\n'),
            ('warning', f' Техобслуживание: {"ВКЛ" if maintenance else "ВЫКЛ"}\n'),
            ('user', f' Регистрация: {"ВКЛ" if registration_enabled else "ВЫКЛ"}\n'),
            ('growth', f' Сигналы: {signal_mode}\n\n'),
            ('clock', f' Онбординг: {delays["onboarding_delay_sec"]} сек\n'),
            ('clock', f' Поиск: {delays["search_alert_delay_sec"]} сек\n'),
            ('clock', f' Неактивность: {delays["inactivity_delay_sec"]} сек'),
        ])
        header = 'Статус системы'
        hpos = text.find(header)
        if hpos >= 0:
            entities.append(
                MessageEntity(
                    type='bold',
                    offset=len(text[:hpos].encode('utf-16-le')) // 2,
                    length=len(header.encode('utf-16-le')) // 2,
                )
            )
        for needle in ('Всего:', 'Приняли условия:', 'Поиск активен:', 'Всего заявок:', 'На проверке:', 'Зачислено:', 'Техобслуживание:', 'Регистрация:', 'Сигналы:', 'Онбординг:', 'Поиск:', 'Неактивность:'):
            pos = text.find(needle)
            if pos >= 0:
                entities.append(
                    MessageEntity(
                        type='bold',
                        offset=len(text[:pos].encode('utf-16-le')) // 2,
                        length=len(needle.encode('utf-16-le')) // 2,
                    )
                )
        # Blockquote on each logical section
        sec1 = text.find(' Всего:')
        sec2 = text.find(' Всего заявок:')
        sec3 = text.find(' Техобслуживание:')
        sec4 = text.find(' Онбординг:')
        if sec1 >= 0 and sec2 > sec1:
            entities.append(MessageEntity(type='blockquote', offset=len(text[:sec1].encode('utf-16-le')) // 2, length=len(text[sec1:sec2].encode('utf-16-le')) // 2))
        if sec2 >= 0 and sec3 > sec2:
            entities.append(MessageEntity(type='blockquote', offset=len(text[:sec2].encode('utf-16-le')) // 2, length=len(text[sec2:sec3].encode('utf-16-le')) // 2))
        if sec3 >= 0 and sec4 > sec3:
            entities.append(MessageEntity(type='blockquote', offset=len(text[:sec3].encode('utf-16-le')) // 2, length=len(text[sec3:sec4].encode('utf-16-le')) // 2))
        if sec4 >= 0:
            entities.append(MessageEntity(type='blockquote', offset=len(text[:sec4].encode('utf-16-le')) // 2, length=len(text[sec4:].encode('utf-16-le')) // 2))
        await send_temp_message(callback.bot, db, user.id, callback.message.chat.id, text, entities, reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_export_report')
async def admin_export_report(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer('Формирую отчет...')
    if not callback.message:
        return
    text, entities = _prompt_payload('clock', 'Загрузка...', 'Формирую отчет.')
    await send_temp_message(callback.bot, db, callback.from_user.id, callback.message.chat.id, text, entities)

    stats = await db.stats()
    pay = await db.payment_stats()
    active_search = await db.count_search_active_users()
    top_users = await db.list_top_balances(limit=25)
    payments = await db.list_recent_payments(limit=200)
    events = await db.list_recent_events(limit=250)

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';')
    writer.writerow(['SKADI REPORT', datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
    writer.writerow([])
    writer.writerow(['METRICS'])
    writer.writerow(['users_total', stats['users']])
    writer.writerow(['accepted_total', stats['accepted']])
    writer.writerow(['pending_queue', stats['pending_messages']])
    writer.writerow(['search_active_users', active_search])
    writer.writerow(['payments_total', int(pay['total'])])
    writer.writerow(['payments_pending_review', int(pay['pending_review'])])
    writer.writerow(['approved_volume', f"{pay['approved_volume']:.2f}"])
    writer.writerow([])

    writer.writerow(['TOP_USERS', 'tg_id', 'username', 'first_name', 'balance', 'search_active'])
    for row in top_users:
        writer.writerow(
            [
                'user',
                int(row['tg_id']),
                row.get('username') or '',
                row.get('first_name') or '',
                f"{float(row.get('balance', 0)):.2f}",
                int(row.get('search_active', 0)),
            ]
        )
    writer.writerow([])

    writer.writerow(
        [
            'PAYMENTS_RECENT',
            'id',
            'tg_id',
            'method',
            'currency',
            'amount',
            'status',
            'reviewed_by',
            'created_at',
        ]
    )
    for row in payments:
        writer.writerow(
            [
                'payment',
                int(row['id']),
                int(row['tg_id']),
                row.get('method') or '',
                row.get('currency') or '',
                f"{float(row.get('amount', 0)):.2f}",
                row.get('status') or '',
                int(row.get('reviewed_by') or 0),
                row.get('created_at') or '',
            ]
        )
    writer.writerow([])

    writer.writerow(['EVENTS_RECENT', 'id', 'tg_id', 'kind', 'details', 'created_at'])
    for row in events:
        writer.writerow(
            [
                'event',
                int(row['id']),
                int(row['tg_id']),
                row.get('kind') or '',
                (row.get('details') or '').replace('\n', ' '),
                row.get('created_at') or '',
            ]
        )

    payload = buffer.getvalue().encode('utf-8-sig')
    doc = BufferedInputFile(payload, filename=f"skadi_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
    await callback.bot.send_document(
        chat_id=callback.message.chat.id,
        document=doc,
        caption='Экспорт отчета готов.',
    )


@router.callback_query(F.data == 'admin_inline_template')
async def admin_inline_template(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    title = await db.get_setting('inline_invite_title', '')
    description = await db.get_setting('inline_invite_description', '')
    btn = await db.get_setting('inline_invite_button_text', '')
    btn_url = await db.get_setting('inline_invite_button_url', '{ref_link}')
    before_txt = await db.get_setting('referrals_intro_before', '')
    after_txt = await db.get_setting('referrals_intro_after', '')
    has_photo = bool((await db.get_setting('inline_invite_photo_file_id', '')).strip())
    if callback.message:
        text, entities = _build_screen(
            'doc',
            'Inline-шаблон',
            [
                (None, f'Заголовок: {title or "—"}\n'),
                (None, f'Описание: {description or "—"}\n'),
                (None, f'Кнопка: {btn or "—"}\n'),
                (None, f'URL: {btn_url or "—"}\n'),
                (None, f'Фото: {"есть" if has_photo else "нет"}\n'),
                (None, f'До отправки: {"заполнен" if before_txt else "пусто"}\n'),
                (None, f'После отправки: {"заполнен" if after_txt else "пусто"}'),
            ],
            'Выберите действие ниже:',
        )
        await callback.message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.callback_query(F.data == 'admin_inline_set_title')
async def admin_inline_set_title(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_inline_title)
    if callback.message:
        await callback.message.answer('Введите заголовок для инлайн-списка:', reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_inline_set_description')
async def admin_inline_set_description(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_inline_description)
    if callback.message:
        await callback.message.answer('Введите описание для инлайн-списка:', reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_inline_set_btn_text')
async def admin_inline_set_btn_text(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_inline_btn_text)
    if callback.message:
        await callback.message.answer('Введите текст inline-кнопки:', reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_inline_set_btn_url')
async def admin_inline_set_btn_url(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_inline_btn_url)
    if callback.message:
        await callback.message.answer(
            'Введите URL кнопки. Можно использовать {ref_link} как плейсхолдер.',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_inline_set_ref_before')
async def admin_inline_set_ref_before(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_ref_before)
    if callback.message:
        await callback.message.answer(
            'Введите текст, который показывается до первой отправки приглашения.',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_inline_set_ref_after')
async def admin_inline_set_ref_after(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_ref_after)
    if callback.message:
        await callback.message.answer(
            'Введите текст, который показывается после отправки приглашения.',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_content_menu')
async def admin_content_menu(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    tpl_id = (await db.get_setting('withdraw_why_template_id', '')).strip()
    if callback.message:
        text, entities = _build_screen(
            'doc',
            'Контент и тексты',
            [
                (None, f'Шаблон верификации: {tpl_id or "не задан"}\n\n'),
                (None, 'Здесь настраивается экран «Зачем это нужно?» — текст, медиа, кнопки.'),
            ],
            'Выберите действие ниже:',
        )
        await callback.message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_content_kb())


@router.callback_query(F.data == 'admin_content_withdraw_why_set')
async def admin_content_withdraw_why_set(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_content_withdraw_why_message)
    if callback.message:
        await callback.message.answer(
            'Отправьте сообщение, которое будет показываться по кнопке "Зачем это нужно?".\n'
            'Поддерживаются: текст, форматирование, custom emoji, фото/видео/документ, inline-кнопки.',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_content_withdraw_why_preview')
async def admin_content_withdraw_why_preview(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    tpl_id_raw = (await db.get_setting('withdraw_why_template_id', '')).strip()
    if not callback.message:
        return
    if not tpl_id_raw.isdigit():
        await callback.message.answer('Шаблон пока не задан.', reply_markup=admin_content_kb())
        return
    tpl = await db.get_template(int(tpl_id_raw))
    if not tpl:
        await callback.message.answer('Шаблон не найден.', reply_markup=admin_content_kb())
        return
    with contextlib.suppress(TelegramNetworkError):
        await callback.bot.copy_message(
            chat_id=callback.message.chat.id,
            from_chat_id=int(tpl['source_chat_id']),
            message_id=int(tpl['source_message_id']),
        )
    await callback.message.answer('Предпросмотр отправлен выше.', reply_markup=admin_content_kb())


@router.message(AdminStates.waiting_content_withdraw_why_message)
async def admin_content_withdraw_why_message(
    message: Message,
    state: FSMContext,
    db: Database,
    admin_ids: set[int],
) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    template_id = await db.add_template(
        name='withdraw_why_info',
        source_chat_id=message.chat.id,
        source_message_id=message.message_id,
    )
    await db.set_setting('withdraw_why_template_id', str(template_id))
    await state.clear()
    await message.answer(
        f'Готово. Шаблон сохранен: #{template_id}\n'
        'Теперь он показывается в кнопке "Зачем это нужно?".',
        reply_markup=admin_content_kb(),
    )


@router.callback_query(F.data == 'admin_inline_template_update')
async def admin_inline_template_update(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_inline_template_message)
    if callback.message:
        await callback.message.answer(
            'Отправьте сообщение-шаблон для inline приглашения.\n'
            'Можно с фото, форматированием, custom emoji и кнопкой.\n'
            'Это сообщение станет шаблоном приглашения для кнопки "Пригласить".',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_inline_template_clear_photo')
async def admin_inline_template_clear_photo(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await db.set_setting('inline_invite_photo_file_id', '')
    await callback.answer('Фото очищено')


@router.message(AdminStates.waiting_inline_template_message)
async def inline_template_message_input(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    src = message
    text = src.html_text or src.caption_html or src.text or src.caption
    if not text:
        await message.answer('Нужен текст или подпись. Попробуйте ещё раз.', reply_markup=state_back_kb('admin'))
        return

    button_text = '🎁 Бесплатный доступ'
    button_url = '{ref_link}'
    if src.reply_markup and getattr(src.reply_markup, 'inline_keyboard', None):
        for row in src.reply_markup.inline_keyboard:
            for btn in row:
                if getattr(btn, 'text', None):
                    button_text = btn.text
                    if getattr(btn, 'url', None):
                        button_url = btn.url
                    break
            else:
                continue
            break

    await db.set_setting('inline_invite_text', text)
    await db.set_setting('inline_invite_button_text', button_text)
    await db.set_setting('inline_invite_button_url', button_url)
    if src.photo:
        await db.set_setting('inline_invite_photo_file_id', src.photo[-1].file_id)

    await state.clear()
    await message.answer(
        'Готово: inline-шаблон обновлен.\n'
        'Теперь кнопка "Пригласить" будет отправлять новый шаблон.',
        reply_markup=admin_inline_template_kb(),
    )


@router.message(AdminStates.waiting_inline_title)
async def admin_inline_title_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if len(raw) < 2:
        await message.answer('Слишком коротко. Введите минимум 2 символа.', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('inline_invite_title', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'Заголовок inline-шаблона обновлен.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.message(AdminStates.waiting_inline_description)
async def admin_inline_description_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if len(raw) < 2:
        await message.answer('Слишком коротко. Введите минимум 2 символа.', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('inline_invite_description', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'Описание inline-шаблона обновлено.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.message(AdminStates.waiting_inline_btn_text)
async def admin_inline_btn_text_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if len(raw) < 1:
        await message.answer('Введите текст кнопки.', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('inline_invite_button_text', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'Текст кнопки inline-шаблона обновлен.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.message(AdminStates.waiting_inline_btn_url)
async def admin_inline_btn_url_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw or ('{ref_link}' not in raw and not (raw.startswith('http://') or raw.startswith('https://'))):
        await message.answer(
            'URL должен начинаться с http(s):// или содержать {ref_link}.',
            reply_markup=state_back_kb('admin'),
        )
        return
    await db.set_setting('inline_invite_button_url', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'URL кнопки inline-шаблона обновлен.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.message(AdminStates.waiting_ref_before)
async def admin_ref_before_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw:
        await message.answer('Текст не может быть пустым.', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('referrals_intro_before', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'Текст до отправки приглашения обновлен.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.message(AdminStates.waiting_ref_after)
async def admin_ref_after_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw:
        await message.answer('Текст не может быть пустым.', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('referrals_intro_after', raw)
    await state.clear()
    text, entities = _build_screen('check', 'Сохранено', [(None, 'Текст после отправки приглашения обновлен.')], 'Выберите действие ниже:')
    await message.answer(text=text, entities=entities, parse_mode=None, reply_markup=admin_inline_template_kb())


@router.callback_query(F.data == 'admin_delays')
async def admin_delays(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return

    await callback.answer()
    await state.set_state(AdminStates.waiting_delay)
    if callback.message:
        await callback.message.answer(
            'Отправьте: <key> <seconds>\n'
            'Доступные key: onboarding_delay_sec, search_alert_delay_sec, inactivity_delay_sec\n'
            'Для отмены: /cancel',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_user_lookup')
async def admin_user_lookup(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_user_lookup)
    if callback.message:
        await callback.message.answer('Отправьте ID пользователя:', reply_markup=state_back_kb('admin'))


@router.message(AdminStates.waiting_user_lookup)
async def admin_user_lookup_input(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw.isdigit():
        await message.answer('Нужен числовой user ID.', reply_markup=state_back_kb('admin'))
        return
    uid = int(raw)
    row = await db.get_user(uid)
    if not row:
        await message.answer('Пользователь не найден.', reply_markup=state_back_kb('admin'))
        return
    await state.clear()
    text = (
        f'Карточка пользователя {uid}\n'
        f"• username: @{row.get('username') or '-'}\n"
        f"• first_name: {row.get('first_name') or '-'}\n"
        f"• accepted: {int(row.get('accepted_terms', 0))}\n"
        f"• balance: {float(row.get('balance', 0)):.2f}\n"
        f"• search_active: {int(row.get('search_active', 0))}\n"
    )
    events = await db.list_user_events(uid, limit=6)
    if events:
        text += '\nПоследние действия:\n'
        for ev in events:
            ts = str(ev.get('created_at', ''))[11:19]
            text += f"• {ts} | {ev.get('kind')} | {ev.get('details') or '-'}\n"
    await message.answer(text, reply_markup=admin_user_actions_kb(uid, bool(int(row.get('search_active', 0)))))


@router.callback_query(F.data.startswith('admin_user_set_balance:'))
async def admin_user_set_balance(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    uid = int(str(callback.data).split(':', 1)[1])
    await callback.answer()
    await state.set_state(AdminStates.waiting_user_balance)
    await state.update_data(target_user_id=uid)
    if callback.message:
        await callback.message.answer(f'Введите новый баланс для {uid}:', reply_markup=state_back_kb('admin'))


@router.message(AdminStates.waiting_user_balance)
async def admin_user_set_balance_input(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    data = await state.get_data()
    uid = int(data.get('target_user_id', 0))
    amount = _parse_amount(message.text or '')
    if uid <= 0 or amount is None:
        await message.answer('Неверное значение. Пример: 250', reply_markup=state_back_kb('admin'))
        return
    await db.set_user_balance(uid, amount)
    await db.add_user_event(uid, 'admin_set_balance', f'new balance {amount:.2f}')
    await state.clear()
    row = await db.get_user(uid)
    active = bool(int(row.get('search_active', 0))) if row else False
    await message.answer(
        f'Баланс пользователя {uid} обновлен: {amount:.2f}',
        reply_markup=admin_user_actions_kb(uid, active),
    )


@router.callback_query(F.data.startswith('admin_user_toggle_search:'))
async def admin_user_toggle_search(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    uid = int(str(callback.data).split(':', 1)[1])
    row = await db.get_user(uid)
    if not row:
        await callback.answer('Пользователь не найден', show_alert=True)
        return
    new_active = int(row.get('search_active', 0)) == 0
    await db.set_search_active(uid, new_active)
    await db.add_user_event(uid, 'admin_toggle_search', 'on' if new_active else 'off')
    await callback.answer('Готово')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=admin_user_actions_kb(uid, new_active))


@router.callback_query(F.data == 'admin_automation')
async def admin_automation(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    mode = await db.get_setting('signal_mode', 'balanced')
    maintenance = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    registration_enabled = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    text = (
        'Автоматизация сервиса\n'
        f"• Техобслуживание: {'ON' if maintenance else 'OFF'}\n"
        f"• Регистрация: {'ON' if registration_enabled else 'OFF'}\n"
        f'• Режим сигналов: {mode}\n\n'
        'Нажмите нужную кнопку, чтобы сразу изменить параметр.'
    )
    if callback.message:
        await callback.message.answer(text, reply_markup=admin_automation_kb(mode, maintenance, registration_enabled))


@router.callback_query(F.data == 'admin_toggle_maintenance')
async def admin_toggle_maintenance(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    current = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    await db.set_setting('maintenance_mode', '0' if current else '1')
    mode = await db.get_setting('signal_mode', 'balanced')
    maintenance = not current
    registration_enabled = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    await callback.answer('Обновлено')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=admin_automation_kb(mode, maintenance, registration_enabled))


@router.callback_query(F.data == 'admin_toggle_registration')
async def admin_toggle_registration(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    current = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    await db.set_setting('registration_enabled', '0' if current else '1')
    mode = await db.get_setting('signal_mode', 'balanced')
    maintenance = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    registration_enabled = not current
    await callback.answer('Обновлено')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=admin_automation_kb(mode, maintenance, registration_enabled))


@router.callback_query(F.data == 'admin_cycle_signal_mode')
async def admin_cycle_signal_mode(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    mode = await db.get_setting('signal_mode', 'balanced')
    next_mode = _cycle_value(mode, ['conservative', 'balanced', 'aggressive'])
    await db.set_setting('signal_mode', next_mode)
    maintenance = (await db.get_setting('maintenance_mode', '0')).strip() == '1'
    registration_enabled = (await db.get_setting('registration_enabled', '1')).strip() == '1'
    await callback.answer('Режим обновлен')
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=admin_automation_kb(next_mode, maintenance, registration_enabled))


@router.callback_query(F.data == 'admin_push_test_signal')
async def admin_push_test_signal(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    users = await db.list_active_search_user_ids()
    text, entities = default_signal_payload()
    sent = 0
    for uid in users:
        try:
            if SIGNAL_IMAGE.exists():
                await callback.bot.send_photo(
                    uid,
                    photo=FSInputFile(str(SIGNAL_IMAGE)),
                    caption=text,
                    caption_entities=entities,
                    parse_mode=None,
                )
            else:
                await callback.bot.send_message(uid, text, entities=entities, parse_mode=None)
            sent += 1
        except Exception:
            pass
    await callback.answer(f'Отправлено: {sent}', show_alert=True)


@router.callback_query(F.data == 'admin_verification_rules')
async def admin_verification_rules(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    fee, friends, min_balance = await _verification_cfg(db)
    text = (
        'Правила верификации вывода\n'
        f'• Оплата: {fee}$\n'
        f'• Друзья: {friends}\n'
        f'• Мин. баланс друга: {min_balance}$\n\n'
        'Нажмите кнопку параметра, чтобы переключить значение.'
    )
    if callback.message:
        await callback.message.answer(text, reply_markup=admin_verification_rules_kb(fee, friends, min_balance))


@router.callback_query(F.data == 'admin_verif_fee_input')
async def admin_verif_fee_input(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_verif_fee)
    if callback.message:
        await callback.message.answer('Введите новую стоимость верификации в $ (целое число):', reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_verif_friends_input')
async def admin_verif_friends_input(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_verif_friends)
    if callback.message:
        await callback.message.answer('Введите нужное количество друзей (целое число):', reply_markup=state_back_kb('admin'))


@router.callback_query(F.data == 'admin_verif_min_input')
async def admin_verif_min_input(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_verif_min_balance)
    if callback.message:
        await callback.message.answer('Введите минимальный баланс друга в $ (целое число):', reply_markup=state_back_kb('admin'))


@router.message(AdminStates.waiting_verif_fee)
async def admin_verif_fee_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw.isdigit():
        await message.answer('Нужно целое число, например: 150', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('verification_fee_usd', raw)
    await state.clear()
    fee, friends, min_balance = await _verification_cfg(db)
    await message.answer('Стоимость обновлена.', reply_markup=admin_verification_rules_kb(fee, friends, min_balance))


@router.message(AdminStates.waiting_verif_friends)
async def admin_verif_friends_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw.isdigit():
        await message.answer('Нужно целое число, например: 3', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('verification_referral_count', raw)
    await state.clear()
    fee, friends, min_balance = await _verification_cfg(db)
    await message.answer('Количество друзей обновлено.', reply_markup=admin_verification_rules_kb(fee, friends, min_balance))


@router.message(AdminStates.waiting_verif_min_balance)
async def admin_verif_min_balance_save(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw.isdigit():
        await message.answer('Нужно целое число, например: 150', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('verification_referral_min_balance', raw)
    await state.clear()
    fee, friends, min_balance = await _verification_cfg(db)
    await message.answer('Минимальный баланс обновлен.', reply_markup=admin_verification_rules_kb(fee, friends, min_balance))


@router.message(AdminStates.waiting_delay)
async def admin_set_delay(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return

    parts = (message.text or '').strip().split()
    if len(parts) != 2:
        await message.answer('Неверный формат. Пример: search_alert_delay_sec 120', reply_markup=state_back_kb('admin'))
        return

    key, seconds = parts
    if key not in {'onboarding_delay_sec', 'search_alert_delay_sec', 'inactivity_delay_sec'}:
        await message.answer('Неизвестный key.', reply_markup=state_back_kb('admin'))
        return
    if not seconds.isdigit():
        await message.answer('Seconds должен быть целым числом.', reply_markup=state_back_kb('admin'))
        return

    await db.set_setting(key, seconds)
    await state.clear()
    await message.answer(f'Сохранено: {key} = {seconds}', reply_markup=admin_kb())


@router.callback_query(F.data == 'admin_templates')
async def admin_templates(callback: CallbackQuery, db: Database, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return

    await callback.answer()
    templates = await db.list_templates()
    if not templates:
        summary = 'Пока нет шаблонов.'
    else:
        summary = 'Шаблоны:\n' + '\n'.join([f"• {t['id']}: {t['name']}" for t in templates[:20]])

    if callback.message:
        await callback.message.answer(summary + '\n\n/new_template - создать новый шаблон', reply_markup=state_back_kb('admin'))


@router.message(Command('new_template'))
async def new_template(message: Message, state: FSMContext, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    await state.set_state(AdminStates.waiting_template_name)
    await message.answer('Введите название шаблона (или /cancel):', reply_markup=state_back_kb('admin'))


@router.message(AdminStates.waiting_template_name)
async def template_name(message: Message, state: FSMContext, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return

    name = (message.text or '').strip()
    if len(name) < 2:
        await message.answer('Название слишком короткое.', reply_markup=state_back_kb('admin'))
        return

    await state.update_data(template_name=name)
    await state.set_state(AdminStates.waiting_template_message)
    await message.answer(
        'Теперь отправьте одно сообщение-шаблон с любым форматированием/вложением. Для отмены: /cancel',
        reply_markup=state_back_kb('admin'),
    )


@router.message(AdminStates.waiting_template_message)
async def template_message(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return

    data = await state.get_data()
    name = str(data.get('template_name', 'Template'))
    template_id = await db.add_template(
        name=name,
        source_chat_id=message.chat.id,
        source_message_id=message.message_id,
    )
    await state.clear()
    await message.answer(f'Шаблон сохранен: ID={template_id}, name={name}', reply_markup=admin_kb())


@router.callback_query(F.data == 'admin_broadcast')
async def admin_broadcast(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return

    await callback.answer()
    await state.set_state(AdminStates.waiting_broadcast)
    if callback.message:
        await callback.message.answer(
            'Отправьте: <template_id> <delay_sec>\n'
            'Пример: 2 0\n'
            'Для отмены: /cancel',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_broadcast_now')
async def admin_broadcast_now(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_broadcast_now)
    if callback.message:
        await callback.message.answer(
            'Отправьте одно сообщение для мгновенной рассылки.\n'
            'Можно с фото/видео/форматированием — бот разошлет как есть.\n'
            'Для отмены: /cancel',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_support_username')
async def admin_support_username(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_support_username)
    if callback.message:
        await callback.message.answer(
            'Введите @username техподдержки (пример: @skadi_support):',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_rules_link')
async def admin_rules_link(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_rules_link)
    if callback.message:
        await callback.message.answer(
            'Введите ссылку на правила сервиса (https://...):',
            reply_markup=state_back_kb('admin'),
        )


@router.callback_query(F.data == 'admin_cryptobot_token')
async def admin_cryptobot_token(callback: CallbackQuery, state: FSMContext, admin_ids: set[int]) -> None:
    if not is_admin_id(admin_ids, callback.from_user.id):
        await callback.answer('Нет прав', show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminStates.waiting_cryptobot_token)
    if callback.message:
        await callback.message.answer(
            'Введите CRYPTOBOT API token (или "off" для отключения):',
            reply_markup=state_back_kb('admin'),
        )


@router.message(AdminStates.waiting_support_username)
async def admin_support_username_set(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not raw or not raw.startswith('@') or len(raw) < 3:
        await message.answer('Неверный формат. Нужен @username', reply_markup=state_back_kb('admin'))
        return
    await db.set_setting('support_username', raw)
    await state.clear()
    await message.answer(f'Сохранено: support_username = {raw}', reply_markup=admin_kb())


@router.message(AdminStates.waiting_rules_link)
async def admin_rules_link_set(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    if not (raw.startswith('http://') or raw.startswith('https://')):
        await message.answer(
            'Нужна корректная ссылка, например https://example.com/rules',
            reply_markup=state_back_kb('admin'),
        )
        return
    await db.set_setting('rules_link', raw)
    await state.clear()
    await message.answer('Ссылка правил сохранена.', reply_markup=admin_kb())


@router.message(AdminStates.waiting_cryptobot_token)
async def admin_cryptobot_token_set(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    raw = (message.text or '').strip()
    token = '' if raw.lower() == 'off' else raw
    await db.set_setting('cryptobot_token', token)
    await state.clear()
    status = 'отключен' if not token else 'сохранен'
    await message.answer(f'CryptoBot token {status}.', reply_markup=admin_kb())


@router.message(AdminStates.waiting_broadcast)
async def broadcast_run(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return

    parts = (message.text or '').split()
    if len(parts) != 2:
        await message.answer('Неверный формат. Нужно: <template_id> <delay_sec>', reply_markup=state_back_kb('admin'))
        return

    template_raw, delay_raw = parts
    if not (template_raw.isdigit() and delay_raw.isdigit()):
        await message.answer('Оба значения должны быть числами.', reply_markup=state_back_kb('admin'))
        return

    template_id = int(template_raw)
    delay_sec = int(delay_raw)
    tpl = await db.get_template(template_id)
    if not tpl:
        await message.answer('Шаблон не найден.', reply_markup=state_back_kb('admin'))
        return

    recipients = await db.list_user_ids()
    for uid in recipients:
        await db.schedule_message(uid, 'broadcast', delay_sec, payload={'template_id': template_id})

    await state.clear()
    await message.answer(f'Поставлено в очередь: {len(recipients)} сообщений.', reply_markup=admin_kb())


@router.message(AdminStates.waiting_broadcast_now)
async def broadcast_now_run(message: Message, state: FSMContext, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return
    recipients = await db.list_user_ids()
    sent = 0
    for uid in recipients:
        if uid == user.id:
            continue
        try:
            await message.copy_to(uid)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(f'Мгновенная рассылка завершена. Успешно отправлено: {sent}', reply_markup=admin_kb())


@router.message(Command('bind_template'))
async def bind_template(message: Message, db: Database, admin_ids: set[int]) -> None:
    user = message.from_user
    if not user or not is_admin_id(admin_ids, user.id):
        return

    parts = (message.text or '').split()
    if len(parts) != 3:
        await message.answer(
            'Формат: /bind_template <target> <template_id>\n'
            'target: onboarding | search | inactivity\n'
            'Пример: /bind_template onboarding 2'
        )
        return

    _, target, template_raw = parts
    if target not in {'onboarding', 'search', 'inactivity'}:
        await message.answer('target должен быть onboarding/search/inactivity')
        return
    if not template_raw.isdigit():
        await message.answer('template_id должен быть числом')
        return

    template_id = int(template_raw)
    tpl = await db.get_template(template_id)
    if not tpl:
        await message.answer('Шаблон не найден')
        return

    key_map = {
        'onboarding': 'onboarding_template_id',
        'search': 'search_template_id',
        'inactivity': 'inactivity_template_id',
    }
    await db.set_setting(key_map[target], str(template_id))
    await message.answer(f'Привязано: {target} -> template {template_id}')


@router.message(Command('cancel'))
async def cancel_state(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer('Действие отменено.')


@router.message()
async def fallback(message: Message, db: Database) -> None:
    user = message.from_user
    if user:
        await cleanup_old_temp(message.bot, db, user.id)
        row = await db.get_user(user.id)
        if row and int(row['accepted_terms']) == 1:
            await refresh_inactivity(db, user.id)
            await send_temp_message(
                message.bot,
                db,
                user.id,
                message.chat.id,
                'Используйте кнопки под главным экраном.',
                important=False,
            )
            return

    await message.answer('Используйте /start для меню или /admin для админ-панели.')


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = load_settings()

    db = Database(settings.db_path)
    await db.init()
    if settings.cryptobot_token:
        current_token = await db.get_setting('cryptobot_token', '')
        if not current_token:
            await db.set_setting('cryptobot_token', settings.cryptobot_token)

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode='HTML'))

    dp = Dispatcher()
    dp.include_router(router)

    dp['db'] = db
    dp['admin_ids'] = settings.admin_ids

    scheduler = asyncio.create_task(scheduler_loop(bot, db, settings.poll_interval_sec))
    try:
        retry_sec = 5
        while True:
            try:
                await dp.start_polling(bot)
                break
            except TelegramNetworkError as exc:
                logging.exception('Polling network error, retry in %ss: %s', retry_sec, exc)
                await asyncio.sleep(retry_sec)
            except OSError as exc:
                logging.exception('OS network error, retry in %ss: %s', retry_sec, exc)
                await asyncio.sleep(retry_sec)
    finally:
        scheduler.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler
        await bot.session.close()


if __name__ == '__main__':
    asyncio.run(main())
