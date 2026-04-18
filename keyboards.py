from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from .premium_emoji import icon_id


def terms_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='☑️',
                    callback_data='terms_accept',
                    icon_custom_emoji_id=icon_id('terms_accept'),
                ),
                InlineKeyboardButton(
                    text='❌',
                    callback_data='terms_decline',
                    icon_custom_emoji_id=icon_id('terms_reject'),
                ),
            ],
        ]
    )


def currency_pick_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='💸', callback_data='currency_set:USD', icon_custom_emoji_id=icon_id('currency_usd')),
                InlineKeyboardButton(text='💸', callback_data='currency_set:EUR', icon_custom_emoji_id=icon_id('currency_eur')),
            ],
            [
                InlineKeyboardButton(text='💸', callback_data='currency_set:RUB', icon_custom_emoji_id=icon_id('currency_rub')),
                InlineKeyboardButton(text='💸', callback_data='currency_set:UAH', icon_custom_emoji_id=icon_id('currency_uah')),
            ],
        ]
    )


def main_kb_raw(support_username: str) -> dict:
    username = (support_username or '@your_support_handle').strip().lstrip('@')
    support_url = f'https://t.me/{username}'
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'Профиль',
                    'callback_data': 'main_profile',
                    'icon_custom_emoji_id': icon_id('user_name'),
                },
                {
                    'text': 'История',
                    'callback_data': 'main_deals',
                    'icon_custom_emoji_id': icon_id('main_history'),
                },
            ],
            [
                {
                    'text': 'Поиск сделки',
                    'callback_data': 'main_search',
                    'icon_custom_emoji_id': icon_id('search'),
                    'style': 'danger',
                }
            ],
            [
                {
                    'text': 'Настройки',
                    'callback_data': 'main_settings',
                    'icon_custom_emoji_id': icon_id('settings'),
                },
                {
                    'text': 'Поддержка',
                    'url': support_url,
                    'icon_custom_emoji_id': icon_id('main_support'),
                },
            ],
        ]
    }


def back_to_main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='Назад', callback_data='main_home', icon_custom_emoji_id=icon_id('arrow_left'))],
        ]
    )


def profile_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='Пополнить', callback_data='main_topup', icon_custom_emoji_id=icon_id('card')),
                InlineKeyboardButton(text='Вывод', callback_data='main_withdraw', icon_custom_emoji_id=icon_id('money_send')),
            ],
            [InlineKeyboardButton(text='Назад', callback_data='main_home', icon_custom_emoji_id=icon_id('arrow_left'))],
        ]
    )


def withdraw_kb_raw(verified: bool, fee_usd: int) -> dict:
    if verified:
        return {
            'inline_keyboard': [
                [
                    {
                        'text': 'Создать заявку на вывод',
                        'callback_data': 'withdraw_create',
                        'icon_custom_emoji_id': icon_id('money_send'),
                    }
                ],
                [
                    {
                        'text': 'Назад',
                        'callback_data': 'main_profile',
                        'icon_custom_emoji_id': icon_id('arrow_left'),
                    }
                ],
            ]
        }
    return {
        'inline_keyboard': [
            [
                {
                    'text': f'Приобрести — {fee_usd}$',
                    'callback_data': 'withdraw_verify_buy',
                    'icon_custom_emoji_id': icon_id('money_send'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'Пригласить 3 друзей',
                    'callback_data': 'withdraw_verify_referrals',
                    'icon_custom_emoji_id': icon_id('users'),
                }
            ],
            [
                {
                    'text': 'Зачем это нужно?',
                    'callback_data': 'withdraw_why_info',
                    'icon_custom_emoji_id': icon_id('info'),
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_profile',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def withdraw_referrals_kb_raw(inline_query_seed: str) -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'Пригласить',
                    'switch_inline_query': inline_query_seed,
                    'icon_custom_emoji_id': icon_id('support'),
                }
            ],
            [
                {
                    'text': 'Проверить прогресс',
                    'callback_data': 'withdraw_verify_referrals',
                    'icon_custom_emoji_id': icon_id('check'),
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_withdraw',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def deals_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='Открыть сканер', callback_data='main_search', icon_custom_emoji_id=icon_id('search'))],
            [InlineKeyboardButton(text='Назад', callback_data='main_home', icon_custom_emoji_id=icon_id('arrow_left'))],
        ]
    )


def deals_kb_raw(filter_key: str, page: int, has_prev: bool, has_next: bool) -> dict:
    filt_labels = {
        'all': 'Все',
        'win': 'Плюс',
        'loss': 'Минус',
        'today': 'Сегодня',
    }
    active = filt_labels.get(filter_key, 'Все')
    prev_cb = f'deals_page:{filter_key}:{max(0, page - 1)}'
    next_cb = f'deals_page:{filter_key}:{page + 1}'
    return {
        'inline_keyboard': [
            [
                {'text': f'Фильтр: {active}', 'callback_data': 'noop', 'icon_custom_emoji_id': icon_id('tag')},
            ],
            [
                {'text': 'Все', 'callback_data': 'deals_filter:all', 'icon_custom_emoji_id': icon_id('check')},
                {'text': 'Плюс', 'callback_data': 'deals_filter:win', 'icon_custom_emoji_id': icon_id('status_active')},
                {'text': 'Минус', 'callback_data': 'deals_filter:loss', 'icon_custom_emoji_id': icon_id('status_inactive')},
                {'text': 'Сегодня', 'callback_data': 'deals_filter:today', 'icon_custom_emoji_id': icon_id('calendar')},
            ],
            [
                {'text': '◀', 'callback_data': prev_cb if has_prev else 'noop', 'icon_custom_emoji_id': icon_id('arrow_left')},
                {'text': '▶', 'callback_data': next_cb if has_next else 'noop', 'icon_custom_emoji_id': icon_id('arrow_right')},
            ],
            [
                {'text': 'Назад', 'callback_data': 'main_home', 'icon_custom_emoji_id': icon_id('arrow_left')},
            ],
        ]
    }


def support_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='Назад', callback_data='main_home', icon_custom_emoji_id=icon_id('arrow_left'))],
        ]
    )


def settings_kb_raw(current_currency: str) -> dict:
    cur = (current_currency or 'USD').upper()
    labels = {'USD': 'USD $', 'EUR': 'EUR €', 'RUB': 'RUB ₽', 'UAH': 'UAH ₴'}
    return {
        'inline_keyboard': [
            [
                {
                    'text': f'Валюта: {labels.get(cur, "USD $")}',
                    'callback_data': 'settings_currency',
                    'icon_custom_emoji_id': icon_id('money'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'Параметры сканера',
                    'callback_data': 'search_params',
                    'icon_custom_emoji_id': icon_id('settings'),
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_home',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def settings_currency_kb_raw(current_currency: str) -> dict:
    cur = (current_currency or 'USD').upper()
    def _btn(text: str, code: str, icon_key: str) -> dict:
        prefix = '✓ ' if cur == code else ''
        return {
            'text': f'{prefix}{text}',
            'callback_data': f'settings_currency_set:{code}',
            'icon_custom_emoji_id': icon_id(icon_key),
        }
    return {
        'inline_keyboard': [
            [
                _btn('USD', 'USD', 'currency_usd'),
                _btn('EUR', 'EUR', 'currency_eur'),
            ],
            [
                _btn('RUB', 'RUB', 'currency_rub'),
                _btn('UAH', 'UAH', 'currency_uah'),
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_settings',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def state_back_kb(target: str = 'home') -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Назад',
                    callback_data=f'state_back:{target}',
                    icon_custom_emoji_id=icon_id('arrow_left'),
                )
            ]
        ]
    )


def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='Обзор системы', callback_data='admin_status', icon_custom_emoji_id=icon_id('desktop')),
                InlineKeyboardButton(text='Тайминги авто-сообщений', callback_data='admin_delays', icon_custom_emoji_id=icon_id('clock')),
            ],
            [
                InlineKeyboardButton(text='Шаблоны сообщений', callback_data='admin_templates', icon_custom_emoji_id=icon_id('folder')),
                InlineKeyboardButton(text='Отложенная рассылка', callback_data='admin_broadcast', icon_custom_emoji_id=icon_id('bell')),
            ],
            [
                InlineKeyboardButton(text='Найти пользователя', callback_data='admin_user_lookup', icon_custom_emoji_id=icon_id('user')),
                InlineKeyboardButton(text='Автоматизация и режимы', callback_data='admin_automation', icon_custom_emoji_id=icon_id('settings')),
            ],
            [
                InlineKeyboardButton(text='Поддержка: username', callback_data='admin_support_username', icon_custom_emoji_id=icon_id('support')),
                InlineKeyboardButton(text='Проверка платежей', callback_data='admin_payments', icon_custom_emoji_id=icon_id('wallet')),
            ],
            [
                InlineKeyboardButton(text='CryptoBot API token', callback_data='admin_cryptobot_token', icon_custom_emoji_id=icon_id('link')),
                InlineKeyboardButton(text='Ссылка на правила', callback_data='admin_rules_link', icon_custom_emoji_id=icon_id('doc')),
            ],
            [
                InlineKeyboardButton(text='Inline приглашения', callback_data='admin_inline_template', icon_custom_emoji_id=icon_id('support')),
                InlineKeyboardButton(text='Контент и тексты', callback_data='admin_content_menu', icon_custom_emoji_id=icon_id('doc')),
            ],
            [
                InlineKeyboardButton(text='Мгновенная рассылка', callback_data='admin_broadcast_now', icon_custom_emoji_id=icon_id('gift')),
            ],
            [
                InlineKeyboardButton(text='Экспорт CSV отчета', callback_data='admin_export_report', icon_custom_emoji_id=icon_id('folder')),
            ],
        ]
    )


def admin_content_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Обновить: Зачем нужна верификация',
                    callback_data='admin_content_withdraw_why_set',
                    icon_custom_emoji_id=icon_id('edit'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Показать текущий шаблон',
                    callback_data='admin_content_withdraw_why_preview',
                    icon_custom_emoji_id=icon_id('media'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Назад в админку',
                    callback_data='state_back:admin',
                    icon_custom_emoji_id=icon_id('arrow_left'),
                )
            ],
        ]
    )


def hide_kb(message_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Скрыть',
                    callback_data=f'hide:{message_id}',
                    icon_custom_emoji_id=icon_id('hide'),
                )
            ]
        ]
    )


def search_control_kb(active: bool) -> InlineKeyboardMarkup:
    action_text = 'Остановить сканирование' if active else 'Запустить сканирование'
    action_cb = 'search_stop' if active else 'search_start'
    action_icon = icon_id('close') if active else icon_id('check')
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=action_text, callback_data=action_cb, icon_custom_emoji_id=action_icon)],
            [
                InlineKeyboardButton(text='Риск', callback_data='search_pref_risk', icon_custom_emoji_id=icon_id('warning')),
                InlineKeyboardButton(text='Профиль X', callback_data='search_pref_target', icon_custom_emoji_id=icon_id('growth')),
            ],
            [
                InlineKeyboardButton(text='Окно скана', callback_data='search_pref_window', icon_custom_emoji_id=icon_id('clock')),
                InlineKeyboardButton(text='Биржи', callback_data='search_pref_exchanges', icon_custom_emoji_id=icon_id('tag')),
            ],
            [InlineKeyboardButton(text='Назад', callback_data='main_home', icon_custom_emoji_id=icon_id('arrow_left'))],
        ]
    )


def search_hub_kb_raw(active: bool) -> dict:
    action_text = 'Остановить поиск' if active else 'Запустить поиск'
    action_cb = 'search_stop' if active else 'search_start'
    action_icon = icon_id('close') if active else icon_id('check')
    action_style = 'danger' if active else 'success'
    return {
        'inline_keyboard': [
            [
                {
                    'text': action_text,
                    'callback_data': action_cb,
                    'icon_custom_emoji_id': action_icon,
                    'style': action_style,
                }
            ],
            [
                {
                    'text': 'Параметры',
                    'callback_data': 'search_params',
                    'icon_custom_emoji_id': icon_id('settings'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_home',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def search_params_kb_raw(prefs: dict) -> dict:
    risk_map = {'conservative': 'Низкий', 'balanced': 'Средний', 'aggressive': 'Высокий'}
    exch_map = {'top3': 'Top-3', 'top5': 'Top-5', 'all': 'All CEX'}
    risk = risk_map.get(str(prefs.get('risk_mode', 'balanced')), 'Сбаланс.')
    target = str(prefs.get('target_profile', 'x2.5-x4.0'))
    window = int(prefs.get('scan_window_sec', 30))
    exchanges = exch_map.get(str(prefs.get('exchanges_mode', 'top5')), 'Top-5')

    return {
        'inline_keyboard': [
            [
                {
                    'text': f'Риск: {risk}',
                    'callback_data': 'search_pref_risk',
                    'icon_custom_emoji_id': icon_id('warning'),
                }
            ],
            [
                {
                    'text': f'Ожидаемая прибыль: {target}',
                    'callback_data': 'search_pref_target',
                    'icon_custom_emoji_id': icon_id('growth'),
                }
            ],
            [
                {
                    'text': f'Скорость поиска: {window} сек',
                    'callback_data': 'search_pref_window',
                    'icon_custom_emoji_id': icon_id('clock'),
                }
            ],
            [
                {
                    'text': f'Биржи: {exchanges}',
                    'callback_data': 'search_pref_exchanges',
                    'icon_custom_emoji_id': icon_id('exchange'),
                }
            ],
            [
                {
                    'text': 'Назад к поиску',
                    'callback_data': 'main_search',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def topup_hub_kb_raw() -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'CryptoBot',
                    'callback_data': 'topup_crypto',
                    'icon_custom_emoji_id': icon_id('bot'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'Ручное пополнение',
                    'callback_data': 'topup_manual',
                    'icon_custom_emoji_id': icon_id('wallet'),
                }
            ],
            [
                {
                    'text': 'История платежей',
                    'callback_data': 'topup_history',
                    'icon_custom_emoji_id': icon_id('archives'),
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_profile',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def topup_history_kb_raw(status: str, page: int, has_prev: bool, has_next: bool) -> dict:
    status_labels = {
        'all': 'Все',
        'approved': 'Зачислен',
        'pending_review': 'Проверка',
        'awaiting_payment': 'Ожидает',
        'rejected': 'Отклонен',
    }
    active = status_labels.get(status, 'Все')
    prev_cb = f'topup_history_page:{status}:{max(0, page - 1)}'
    next_cb = f'topup_history_page:{status}:{page + 1}'
    return {
        'inline_keyboard': [
            [
                {'text': f'Статус: {active}', 'callback_data': 'noop', 'icon_custom_emoji_id': icon_id('archives')},
            ],
            [
                {'text': 'Все', 'callback_data': 'topup_history_filter:all', 'icon_custom_emoji_id': icon_id('check')},
                {'text': 'Зачислен', 'callback_data': 'topup_history_filter:approved', 'icon_custom_emoji_id': icon_id('status_active')},
                {'text': 'Проверка', 'callback_data': 'topup_history_filter:pending_review', 'icon_custom_emoji_id': icon_id('clock')},
            ],
            [
                {'text': 'Ожидает', 'callback_data': 'topup_history_filter:awaiting_payment', 'icon_custom_emoji_id': icon_id('warning')},
                {'text': 'Отклонен', 'callback_data': 'topup_history_filter:rejected', 'icon_custom_emoji_id': icon_id('status_inactive')},
            ],
            [
                {'text': '◀', 'callback_data': prev_cb if has_prev else 'noop', 'icon_custom_emoji_id': icon_id('arrow_left')},
                {'text': '▶', 'callback_data': next_cb if has_next else 'noop', 'icon_custom_emoji_id': icon_id('arrow_right')},
            ],
            [
                {'text': 'Назад', 'callback_data': 'main_topup', 'icon_custom_emoji_id': icon_id('arrow_left')},
            ],
        ]
    }


def topup_crypto_assets_kb_raw() -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'USDT (TRC20)',
                    'callback_data': 'topup_crypto_asset:USDT',
                    'icon_custom_emoji_id': icon_id('money'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'TON',
                    'callback_data': 'topup_crypto_asset:TON',
                    'icon_custom_emoji_id': icon_id('coinmarketcap'),
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_topup',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def topup_manual_currency_kb_raw() -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'RUB',
                    'callback_data': 'topup_manual_currency:RUB',
                    'icon_custom_emoji_id': icon_id('money'),
                },
                {
                    'text': 'BYN',
                    'callback_data': 'topup_manual_currency:BYN',
                    'icon_custom_emoji_id': icon_id('money'),
                },
                {
                    'text': 'UAH',
                    'callback_data': 'topup_manual_currency:UAH',
                    'icon_custom_emoji_id': icon_id('money'),
                },
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_topup',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def payment_check_kb_raw(payment_id: int) -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'Проверить оплату',
                    'callback_data': f'topup_check_crypto:{payment_id}',
                    'icon_custom_emoji_id': icon_id('check'),
                    'style': 'primary',
                }
            ],
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_topup',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ],
        ]
    }


def topup_back_kb_raw() -> dict:
    return {
        'inline_keyboard': [
            [
                {
                    'text': 'Назад',
                    'callback_data': 'main_topup',
                    'icon_custom_emoji_id': icon_id('arrow_left'),
                }
            ]
        ]
    }


def admin_payment_review_kb(payment_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Подтвердить пополнение',
                    callback_data=f'admin_pay_approve:{payment_id}',
                    icon_custom_emoji_id=icon_id('check'),
                ),
                InlineKeyboardButton(
                    text='Отклонить заявку',
                    callback_data=f'admin_pay_reject:{payment_id}',
                    icon_custom_emoji_id=icon_id('close'),
                ),
            ]
            ,
            [
                InlineKeyboardButton(
                    text='Отклонить: проблема с чеком',
                    callback_data=f'admin_pay_reject_r:{payment_id}:receipt',
                    icon_custom_emoji_id=icon_id('doc'),
                ),
                InlineKeyboardButton(
                    text='Отклонить: неверная сумма',
                    callback_data=f'admin_pay_reject_r:{payment_id}:amount',
                    icon_custom_emoji_id=icon_id('wallet'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Отклонить: дубликат платежа',
                    callback_data=f'admin_pay_reject_r:{payment_id}:duplicate',
                    icon_custom_emoji_id=icon_id('warning'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Назад к очереди',
                    callback_data='admin_payments',
                    icon_custom_emoji_id=icon_id('arrow_left'),
                ),
                InlineKeyboardButton(
                    text='В главное меню админки',
                    callback_data='state_back:admin',
                    icon_custom_emoji_id=icon_id('settings'),
                ),
            ],
        ]
    )


def admin_payments_queue_kb(items: list[dict]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for item in items[:20]:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"#{int(item['id'])} {float(item['amount']):.2f} {item['currency']}",
                    callback_data=f"admin_pay_open:{int(item['id'])}",
                    icon_custom_emoji_id=icon_id('wallet'),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text='Обновить очередь',
                callback_data='admin_payments',
                icon_custom_emoji_id=icon_id('loading'),
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_user_actions_kb(user_id: int, search_active: bool) -> InlineKeyboardMarkup:
    toggle_text = 'Остановить поиск сделок' if search_active else 'Запустить поиск сделок'
    toggle_cb = f'admin_user_toggle_search:{user_id}'
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Изменить баланс пользователя',
                    callback_data=f'admin_user_set_balance:{user_id}',
                    icon_custom_emoji_id=icon_id('wallet'),
                ),
                InlineKeyboardButton(
                    text=toggle_text,
                    callback_data=toggle_cb,
                    icon_custom_emoji_id=icon_id('search'),
                ),
            ]
        ]
    )


def admin_automation_kb(mode: str, maintenance: bool, registration_enabled: bool) -> InlineKeyboardMarkup:
    mode_label = {
        'conservative': 'Сигналы: Консервативный',
        'balanced': 'Сигналы: Сбалансированный',
        'aggressive': 'Сигналы: Агрессивный',
    }.get(mode, 'Сигналы: Сбалансированный')
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Техобслуживание: ВКЛ' if maintenance else 'Техобслуживание: ВЫКЛ',
                    callback_data='admin_toggle_maintenance',
                    icon_custom_emoji_id=icon_id('warning'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Регистрация новых: ВКЛ' if registration_enabled else 'Регистрация новых: ВЫКЛ',
                    callback_data='admin_toggle_registration',
                    icon_custom_emoji_id=icon_id('user'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=mode_label,
                    callback_data='admin_cycle_signal_mode',
                    icon_custom_emoji_id=icon_id('growth'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Отправить тестовый сигнал активным',
                    callback_data='admin_push_test_signal',
                    icon_custom_emoji_id=icon_id('storm'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Правила верификации вывода',
                    callback_data='admin_verification_rules',
                    icon_custom_emoji_id=icon_id('check'),
                )
            ],
        ]
    )


def admin_inline_template_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text='Загрузить новый шаблон',
                    callback_data='admin_inline_template_update',
                    icon_custom_emoji_id=icon_id('edit'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Изменить заголовок в списке',
                    callback_data='admin_inline_set_title',
                    icon_custom_emoji_id=icon_id('write'),
                ),
                InlineKeyboardButton(
                    text='Изменить описание в списке',
                    callback_data='admin_inline_set_description',
                    icon_custom_emoji_id=icon_id('doc'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Изменить текст кнопки',
                    callback_data='admin_inline_set_btn_text',
                    icon_custom_emoji_id=icon_id('edit'),
                ),
                InlineKeyboardButton(
                    text='Изменить URL кнопки',
                    callback_data='admin_inline_set_btn_url',
                    icon_custom_emoji_id=icon_id('link'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Текст до приглашения',
                    callback_data='admin_inline_set_ref_before',
                    icon_custom_emoji_id=icon_id('user'),
                ),
                InlineKeyboardButton(
                    text='Текст после приглашения',
                    callback_data='admin_inline_set_ref_after',
                    icon_custom_emoji_id=icon_id('check'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Удалить фото из шаблона',
                    callback_data='admin_inline_template_clear_photo',
                    icon_custom_emoji_id=icon_id('trash'),
                )
            ],
            [
                InlineKeyboardButton(
                    text='Назад',
                    callback_data='state_back:admin',
                    icon_custom_emoji_id=icon_id('arrow_left'),
                )
            ],
        ]
    )


def admin_verification_rules_kb(fee: int, friends: int, min_balance: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f'Стоимость верификации: {fee}$',
                    callback_data='admin_verif_fee_input',
                    icon_custom_emoji_id=icon_id('money_send'),
                )
            ],
            [
                InlineKeyboardButton(
                    text=f'Кол-во друзей: {friends}',
                    callback_data='admin_verif_friends_input',
                    icon_custom_emoji_id=icon_id('users'),
                ),
                InlineKeyboardButton(
                    text=f'Мин. баланс друга: {min_balance}$',
                    callback_data='admin_verif_min_input',
                    icon_custom_emoji_id=icon_id('wallet'),
                ),
            ],
            [
                InlineKeyboardButton(
                    text='Назад',
                    callback_data='admin_automation',
                    icon_custom_emoji_id=icon_id('arrow_left'),
                )
            ],
        ]
    )
