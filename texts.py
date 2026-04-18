from __future__ import annotations

from aiogram.types import MessageEntity

from .premium_emoji import build_text_with_custom_emoji


def _utf16_len(value: str) -> int:
    return len(value.encode('utf-16-le')) // 2


def _merge_segments(
    left: tuple[str, list[MessageEntity]],
    right: tuple[str, list[MessageEntity]],
) -> tuple[str, list[MessageEntity]]:
    left_text, left_entities = left
    right_text, right_entities = right
    shift = _utf16_len(left_text)
    shifted = []
    for ent in right_entities:
        shifted.append(ent.model_copy(update={'offset': int(ent.offset) + shift}))
    return left_text + right_text, [*left_entities, *shifted]


def _append_bold_labels(text: str, entities: list[MessageEntity], labels: list[str]) -> None:
    for label in labels:
        pos = text.find(label)
        if pos >= 0:
            entities.append(
                MessageEntity(
                    type='bold',
                    offset=_utf16_len(text[:pos]),
                    length=_utf16_len(label),
                )
            )


def _append_bold_line(text: str, entities: list[MessageEntity], line: str) -> None:
    pos = text.find(line)
    if pos >= 0:
        entities.append(
            MessageEntity(
                type='bold',
                offset=_utf16_len(text[:pos]),
                length=_utf16_len(line),
            )
        )


def _append_bold_before_colon(text: str, entities: list[MessageEntity]) -> None:
    line_start = 0
    for line in text.splitlines():
        colon = line.find(':')
        if colon > 0:
            prefix = line[:colon]
            if '://' not in prefix and any(ch.isalpha() for ch in prefix):
                entities.append(
                    MessageEntity(
                        type='bold',
                        offset=_utf16_len(text[:line_start]),
                        length=_utf16_len(line[:colon + 1]),
                    )
                )
        line_start += len(line) + 1


def _build_screen(icon_key: str, title: str, body_parts: list[tuple[str | None, str]], action_text: str) -> tuple[str, list[MessageEntity]]:
    top_line = f'{title}'
    bottom_line = action_text
    top = build_text_with_custom_emoji([(icon_key, top_line + '\n\n')])
    body = build_text_with_custom_emoji(body_parts)
    bottom = build_text_with_custom_emoji([(None, '\n\n'), ('arrow_down', bottom_line)])
    text, entities = _merge_segments(_merge_segments(top, body), bottom)
    _append_bold_line(text, entities, top_line)
    _append_bold_line(text, entities, bottom_line)
    _append_bold_before_colon(text, entities)
    return text, entities


def _fmt_money(value: float, currency: str) -> str:
    cur = currency.upper()
    if cur == 'USD':
        return f'{value:,.2f}$'.replace(',', ' ')
    if cur == 'EUR':
        return f"{value:,.2f} €".replace(',', ' ')
    if cur == 'RUB':
        return f"{value:,.0f}₽".replace(',', '.')
    if cur == 'UAH':
        return f"{value:,.0f}₴".replace(',', ' ')
    return f'{value:,.2f}'.replace(',', ' ')


def _convert_from_usd(amount_usd: float, target: str) -> float:
    rates = {'USD': 1.0, 'EUR': 0.92, 'RUB': 100.0, 'UAH': 39.0}
    return amount_usd * rates.get(target.upper(), 1.0)


def rules_intro_html(rules_link: str) -> tuple[str, list[MessageEntity]]:
    title = 'Правила сервиса'
    footer = 'Выберите действие ниже:'
    text, entities = build_text_with_custom_emoji([
        ('lock_secondary', title + '\n\n'),
        (None, 'Ознакомьтесь с правилами сервиса: ссылка'),
        (None, '\n\n'),
        ('arrow_down', footer),
    ])
    _append_bold_line(text, entities, title)
    _append_bold_line(text, entities, footer)
    _append_bold_before_colon(text, entities)
    link_pos = text.find('ссылка')
    if link_pos >= 0:
        entities.append(
            MessageEntity(
                type='text_link',
                offset=_utf16_len(text[:link_pos]),
                length=_utf16_len('ссылка'),
                url=rules_link,
            )
        )
    return text, entities


def rules_declined_html() -> tuple[str, list[MessageEntity]]:
    title = 'Условия не приняты'
    footer = 'Выберите действие ниже:'
    text, entities = build_text_with_custom_emoji([
        ('warning', title + '\n\n'),
        (None, 'Вы отклонили условия использования. Начнем заново?'),
        (None, '\n\n'),
        ('arrow_down', footer),
    ])
    _append_bold_line(text, entities, title)
    _append_bold_line(text, entities, footer)
    return text, entities


def currency_prompt_html() -> tuple[str, list[MessageEntity]]:
    title = 'Валюта'
    footer = 'Выберите действие ниже:'
    text, entities = build_text_with_custom_emoji([
        ('money', title + '\n\n'),
        (None, 'Установите валюту, которая будет отображаться в боте.'),
        (None, '\n\n'),
        ('arrow_down', footer),
    ])
    _append_bold_line(text, entities, title)
    _append_bold_line(text, entities, footer)
    return text, entities


def _exchange_parts(mode: str) -> list[tuple[str | None, str]]:
    if mode == 'top3':
        return [
            ('binance', ''),
            (None, ' '),
            ('bybit', ''),
            (None, ' '),
            ('okx', ''),
        ]
    if mode == 'all':
        return [
            ('binance', ''),
            (None, ' '),
            ('bybit', ''),
            (None, ' '),
            ('okx', ''),
            (None, ' '),
            ('mexc', ''),
            (None, ' '),
            ('kucoin', ''),
            (None, ' '),
            ('coinbase', ''),
        ]
    return [
        ('binance', ''),
        (None, ' '),
        ('bybit', ''),
        (None, ' '),
        ('okx', ''),
        (None, ' '),
        ('mexc', ''),
        (None, ' '),
        ('kucoin', ''),
    ]


def terms_payload() -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'lock_secondary',
        'Skadi Intelligence Terminal',
        [
            (None, 'Нажимая "Принять условия", вы подтверждаете согласие с пользовательским соглашением и политикой конфиденциальности.\n\n'),
            (None, 'Важно: сервис предоставляет информационно-аналитические данные. Он не является финансовой организацией, не оказывает брокерские услуги и не принимает средства в доверительное управление.'),
        ],
        'Выберите действие ниже:',
    )


def main_menu_payload() -> tuple[str, list[MessageEntity]]:
    header = 'skadi scanner — автоматизированный интеллект для вашего капитала.'
    quote_block = (
        'Мониторинг всех бирж 24/7.\n'
        'Алгоритмический отбор сделок.\n'
        'Верификация сделок нейронной сетью skadi.'
    )

    text, entities = build_text_with_custom_emoji([
        ('heart', header + '\n'),
        (None, quote_block + '\n\n'),
        ('arrow_down', 'Выберите действие ниже:'),
    ])

    header_pos = text.find(header)
    quote_pos = text.find(quote_block)
    if header_pos >= 0:
        entities.append(
            MessageEntity(
                type='bold',
                offset=_utf16_len(text[:header_pos]),
                length=_utf16_len(header),
            )
        )
    if quote_pos >= 0:
        entities.append(
            MessageEntity(
                type='blockquote',
                offset=_utf16_len(text[:quote_pos]),
                length=_utf16_len(quote_block),
            )
        )
    _append_bold_line(text, entities, 'Выберите действие ниже:')
    return text, entities


def offer_payload() -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'lock_primary',
        'Оферта и политика',
        [
            (None, '1) Сервис предоставляет только аналитическую и справочную информацию.\n'),
            (None, '2) Материалы не являются инвестиционной рекомендацией.\n'),
            (None, '3) Сервис предоставляет аналитические сигналы и рыночные метрики.\n'),
            (None, '4) Пользователь самостоятельно принимает решения и несет риски.\n'),
        ],
        'Выберите действие ниже:',
    )


def search_wait_payload() -> tuple[str, list[MessageEntity]]:
    return build_text_with_custom_emoji([
        ('clock', 'Поиск перспективной сделки запущен.\n'),
        ('bell', 'Когда система обнаружит аномалию ликвидности/спреда, вы получите уведомление.'),
    ])


def profile_payload(first_name: str, tg_id: int, balance: float, search_status: str, currency: str) -> tuple[str, list[MessageEntity]]:
    cur = currency.upper()
    balance_local = _convert_from_usd(balance, cur)
    profit_usd = max(0.0, balance * 0.2)
    profit_local = _convert_from_usd(profit_usd, cur)
    top_label = 'Профиль'
    top = build_text_with_custom_emoji([('user_profile_custom', top_label + '\n')])
    q1 = build_text_with_custom_emoji([
        ('user_name', f' Имя: {first_name}\n'),
        ('user_id', f' ID: {tg_id}\n'),
        ('money', f"  Баланс: {_fmt_money(balance, 'USD')} | {_fmt_money(balance_local, cur)}"),
    ])
    search_line = build_text_with_custom_emoji([
        ('search', f' Поиск сделок: {search_status}')
    ])
    q2 = build_text_with_custom_emoji([
        ('growth', ' Winrate: 71%\n'),
        ('money_send', f"  Профит: {_fmt_money(profit_usd, 'USD')} | {_fmt_money(profit_local, cur)}\n"),
        ('deals_today', '  Сделок сегодня: 6'),
    ])
    bottom = build_text_with_custom_emoji([('arrow_down', 'Выберите действие ниже:')])

    text, entities = top
    q1_start = _utf16_len(text)
    text, entities = _merge_segments((text, entities), q1)
    q1_len = _utf16_len(text) - q1_start
    text, entities = _merge_segments((text, entities), ( '\n\n', []))
    text, entities = _merge_segments((text, entities), search_line)
    text, entities = _merge_segments((text, entities), ( '\n\n', []))
    q2_start = _utf16_len(text)
    text, entities = _merge_segments((text, entities), q2)
    q2_len = _utf16_len(text) - q2_start
    text, entities = _merge_segments((text, entities), ( '\n\n', []))
    text, entities = _merge_segments((text, entities), bottom)

    top_pos = text.find(top_label)
    if top_pos >= 0:
        entities.append(
            MessageEntity(
                type='bold',
                offset=_utf16_len(text[:top_pos]),
                length=_utf16_len(top_label),
            )
        )
    entities.append(
        MessageEntity(type='blockquote', offset=q1_start, length=q1_len)
    )
    entities.append(
        MessageEntity(type='blockquote', offset=q2_start, length=q2_len)
    )
    _append_bold_line(text, entities, 'Выберите действие ниже:')
    _append_bold_before_colon(text, entities)
    return text, entities


def deals_payload(rows: list[dict], filter_name: str, page: int, total: int, page_size: int) -> tuple[str, list[MessageEntity]]:
    body: list[tuple[str | None, str]] = []
    if not rows:
        body.append((None, 'Сделок по фильтру пока нет.\n'))
    else:
        for row in rows:
            body.append(
                (
                    None,
                    f"• {row['pair']}   {row['pnl']}   {row['time']}\n",
                )
            )
    pages = max(1, (total + page_size - 1) // page_size)
    body.append((None, f'\nСтраница {page + 1}/{pages} • Фильтр: {filter_name}'))
    text, entities = _build_screen('archives', 'История сделок', body, 'Выберите действие ниже:')
    for row in rows:
        _append_bold_labels(text, entities, [str(row['pair'])])
    return text, entities


def topup_payload() -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'card',
        'Пополнение',
        [
            ('bot', ' CryptoBot — мгновенное пополнение в криптовалюте.\n'),
            ('wallet', ' Ручное пополнение — RUB/BYN/UAH с проверкой чека админом.\n'),
            ('archives', ' История платежей — статусы и детали всех заявок.'),
        ],
        'Выберите действие ниже:',
    )


def topup_crypto_payload() -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'bot',
        'Пополнение через CryptoBot',
        [
            (None, 'Выберите актив и сумму. После создания счёта откройте ссылку и оплатите перевод.\n\n'),
            ('check', ' После оплаты нажмите "Проверить оплату".'),
        ],
        'Выберите действие ниже:',
    )


def topup_manual_payload() -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'wallet',
        'Ручное пополнение',
        [
            (None, 'Поддерживаемые валюты: RUB, BYN, UAH.\n'),
            (None, 'После выбора валюты отправьте сумму, затем загрузите чек.'),
        ],
        'Выберите действие ниже:',
    )


def topup_history_payload(items: list[dict], status_filter: str, page: int, total: int, page_size: int) -> tuple[str, list[MessageEntity]]:
    lines: list[tuple[str | None, str]] = []
    if not items:
        lines.append((None, 'Пока нет платежей.\n'))
    else:
        for row in items[:8]:
            status = str(row.get('status', 'pending'))
            status_human = {
                'pending': 'В ожидании',
                'pending_review': 'На проверке',
                'approved': 'Зачислен',
                'rejected': 'Отклонен',
                'awaiting_payment': 'Ожидает оплаты',
            }.get(status, status)
            lines.append((None, f"• #{row['id']}  {row['currency']}  {float(row['amount']):.2f}  {status_human}\n"))
    pages = max(1, (total + page_size - 1) // page_size)
    lines.append((None, f'\nСтраница {page + 1}/{pages} • Фильтр: {status_filter}'))
    return _build_screen('archives', 'История платежей', lines, 'Выберите действие ниже:')


def topup_crypto_invoice_payload(asset: str, amount: float, pay_url: str) -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'bot',
        'Счёт создан',
        [
            (None, f'Актив: {asset}\n'),
            (None, f'Сумма: {amount:.2f}\n'),
            ('link', f' Ссылка на оплату: {pay_url}\n\n'),
            ('check', ' После оплаты нажмите "Проверить оплату".'),
        ],
        'Выберите действие ниже:',
    )


def settings_payload(currency: str) -> tuple[str, list[MessageEntity]]:
    cur = (currency or 'USD').upper()
    return _build_screen(
        'settings',
        'Настройки',
        [
            ('money', f' Валюта отображения: {cur}\n'),
            ('settings', ' Параметры сканера: настраиваемые\n'),
            ('bell', ' Уведомления: включены'),
        ],
        'Выберите действие ниже:',
    )


def settings_currency_payload(currency: str) -> tuple[str, list[MessageEntity]]:
    cur = (currency or 'USD').upper()
    return _build_screen(
        'money',
        'Смена валюты',
        [
            (None, f'Текущая валюта: {cur}\n'),
            (None, 'Выберите новую валюту для отображения баланса и профита.'),
        ],
        'Выберите действие ниже:',
    )


def support_payload(support_username: str = '@your_support_handle') -> tuple[str, list[MessageEntity]]:
    return _build_screen(
        'support',
        'Поддержка',
        [
            (None, f'Связь с техподдержкой: {support_username}\n'),
            (None, 'Обычно отвечаем в течение 5-15 минут.'),
        ],
        'Выберите действие ниже:',
    )


def withdraw_payload(verified: bool, fee_usd: int, required_referrals: int, min_balance: int) -> tuple[str, list[MessageEntity]]:
    if verified:
        text, entities = build_text_with_custom_emoji([
            ('money_send', 'Вывод\n'),
            (None, 'Верификация: '),
            ('check', ''),
            (None, '\n\n'),
            (None, 'Ваш аккаунт верифицирован.\n'),
            (None, 'Можно создавать заявки на вывод средств.\n\n'),
            ('arrow_down', 'Выберите действие ниже:'),
        ])
        _append_bold_line(text, entities, 'Вывод')
        _append_bold_line(text, entities, 'Выберите действие ниже:')
        _append_bold_before_colon(text, entities)
        return text, entities

    text, entities = build_text_with_custom_emoji([
        ('money_send', 'Вывод\n'),
        (None, 'Верификация: '),
        ('verify_no', ''),
        (None, '\n\n'),
        (None, f'Для вывода нужно пройти верификацию одним из способов:\n'),
        (None, f'• Оплатить {fee_usd}$\n'),
        (None, f'• Пригласить {required_referrals} друзей, каждый пополняет баланс минимум на {min_balance}$\n\n'),
        ('arrow_down', 'Выберите действие ниже:'),
    ])
    _append_bold_line(text, entities, 'Вывод')
    _append_bold_line(text, entities, 'Выберите действие ниже:')
    _append_bold_before_colon(text, entities)
    return text, entities


def withdraw_referrals_payload(
    ref_link: str,
    invited_ok: int,
    required_referrals: int,
    min_balance: int,
    intro_text: str = '',
) -> tuple[str, list[MessageEntity]]:
    intro = (intro_text or '').strip()
    text, entities = build_text_with_custom_emoji([
        ('users', 'Реферальная верификация\n'),
        (None, f'Прогресс: {invited_ok}/{required_referrals}\n'),
        (None, f'Условие: у каждого приглашенного баланс от {min_balance}$\n\n'),
        (None, (intro + '\n\n') if intro else ''),
        ('link', f' Ссылка: {ref_link}\n\n'),
        ('arrow_down', 'Выберите действие ниже:'),
    ])
    _append_bold_line(text, entities, 'Реферальная верификация')
    _append_bold_line(text, entities, 'Выберите действие ниже:')
    _append_bold_before_colon(text, entities)
    return text, entities


def build_support_payload(support_username: str) -> tuple[str, list[MessageEntity]]:
    return support_payload(support_username)


def search_screen_payload(active: bool, prefs: dict) -> tuple[str, list[MessageEntity]]:
    status = 'активен' if active else 'остановлен'
    status_icon = 'status_active' if active else 'status_inactive'
    risk_map = {'conservative': 'Низкий', 'balanced': 'Средний', 'aggressive': 'Высокий'}
    mode = str(prefs.get('exchanges_mode', 'top3'))
    risk = risk_map.get(str(prefs.get('risk_mode', 'balanced')), 'Сбалансированный')
    target = str(prefs.get('target_profile', 'x2.5-x4.0'))
    window = int(prefs.get('scan_window_sec', 30))

    title = 'Поиск сделки'
    subtitle = f'Статус: {status}'
    top_text = build_text_with_custom_emoji([
        ('search', title + '\n\n'),
        (status_icon, subtitle + '\n\n'),
    ])
    quote_text = build_text_with_custom_emoji([
        (None, f'• Риск: {risk}\n'),
        (None, f'• Ожидаемая прибыль: {target}\n'),
        (None, f'• Скорость поиска: {window} сек\n'),
        (None, '• Биржи: '),
        *_exchange_parts(mode),
    ])
    bottom_text = build_text_with_custom_emoji([
        (None, '\n\n'),
        ('sparkles', 'Сканер моделирует сценарии с потенциалом движения и присылает сигнал при срабатывании фильтров.'),
        (None, '\n\n'),
        ('arrow_down', 'Нажмите, что изменить:'),
    ])
    text, entities = _merge_segments(_merge_segments(top_text, quote_text), bottom_text)

    title_pos = text.find(title)
    subtitle_pos = text.find(subtitle)
    quote_value = quote_text[0]
    quote_pos = text.find(quote_value)
    if title_pos >= 0:
        entities.append(MessageEntity(type='bold', offset=_utf16_len(text[:title_pos]), length=_utf16_len(title)))
    if subtitle_pos >= 0:
        entities.append(MessageEntity(type='bold', offset=_utf16_len(text[:subtitle_pos]), length=_utf16_len(subtitle)))
    if quote_pos >= 0:
        entities.append(MessageEntity(type='blockquote', offset=_utf16_len(text[:quote_pos]), length=_utf16_len(quote_value)))
    _append_bold_labels(text, entities, ['Риск:', 'Ожидаемая прибыль:', 'Скорость поиска:', 'Биржи:'])
    _append_bold_line(text, entities, 'Нажмите, что изменить:')
    return text, entities


def search_params_payload(prefs: dict) -> tuple[str, list[MessageEntity]]:
    risk_map = {
        'conservative': 'Низкий',
        'balanced': 'Средний',
        'aggressive': 'Высокий',
    }
    mode = str(prefs.get('exchanges_mode', 'top5'))
    risk = risk_map.get(str(prefs.get('risk_mode', 'balanced')), 'Сбалансированный')
    target = str(prefs.get('target_profile', 'x2.5-x4.0'))
    window = int(prefs.get('scan_window_sec', 30))

    title = 'Параметры сканирования'
    top_text = build_text_with_custom_emoji([('settings', title + '\n\n')])
    quote_text = build_text_with_custom_emoji([
        (None, f'• Риск: {risk}\n'),
        (None, f'• Ожидаемая прибыль: {target}\n'),
        (None, f'• Скорость поиска: {window} сек\n'),
        (None, '• Биржи: '),
        *_exchange_parts(mode),
    ])
    bottom_text = build_text_with_custom_emoji([
        (None, '\n\n'),
        ('arrow_down', 'Нажмите, что изменить:'),
    ])
    text, entities = _merge_segments(_merge_segments(top_text, quote_text), bottom_text)

    title_pos = text.find(title)
    quote_value = quote_text[0]
    quote_pos = text.find(quote_value)
    if title_pos >= 0:
        entities.append(MessageEntity(type='bold', offset=_utf16_len(text[:title_pos]), length=_utf16_len(title)))
    if quote_pos >= 0:
        entities.append(MessageEntity(type='blockquote', offset=_utf16_len(text[:quote_pos]), length=_utf16_len(quote_value)))
    _append_bold_labels(
        text,
        entities,
        ['Риск:', 'Ожидаемая прибыль:', 'Скорость поиска:', 'Биржи:'],
    )
    _append_bold_line(text, entities, 'Нажмите, что изменить:')
    return text, entities


def default_signal_payload() -> tuple[str, list[MessageEntity]]:
    return build_text_with_custom_emoji([
        ('storm', 'Найдена перспективная сделка:\n'),
        (None, '• Пара: BTC/USDT\n'),
        (None, '• Потенциал: x3.8\n'),
        (None, '• Волатильность: повышенная\n'),
        (None, '• Риск-профиль: агрессивный\n\n'),
        (None, 'Сигнал сформирован по текущим рыночным параметрам.'),
    ])


def default_onboarding_payload() -> tuple[str, list[MessageEntity]]:
    return build_text_with_custom_emoji([
        ('sprout', 'Добро пожаловать в Skadi.\n'),
        (None, 'Подготовили для вас персональный обзор терминала и стартовые сигналы.'),
    ])


def default_inactivity_payload() -> tuple[str, list[MessageEntity]]:
    return build_text_with_custom_emoji([
        ('bell', 'Skadi обнаружил новую волатильность в стаканах.\n'),
        (None, 'Вернитесь в терминал, чтобы проверить свежие сигналы.'),
    ])
