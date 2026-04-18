from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from aiogram.types import MessageEntity


@dataclass(frozen=True)
class PremiumEmoji:
    key: str
    label_ru: str
    emoji_id: str
    fallback: str


# Базовый UI-набор (по твоему списку "аккуратных" премиум-иконок)
EMOJI: dict[str, PremiumEmoji] = {
    # Системные
    'settings': PremiumEmoji('settings', 'настройки', '5870982283724328568', '⚙️'),
    'info': PremiumEmoji('info', 'инфо', '6028435952299413210', 'ℹ'),
    'bot': PremiumEmoji('bot', 'бот', '6030400221232501136', '🤖'),
    'bell': PremiumEmoji('bell', 'уведомление', '6039486778597970865', '🔔'),
    'clock': PremiumEmoji('clock', 'часы', '5983150113483134607', '⏰'),
    'calendar': PremiumEmoji('calendar', 'календарь', '5890937706803894250', '📅'),
    'loading': PremiumEmoji('loading', 'загрузка', '5345906554510012647', '🔄'),

    # Пользователь/коммуникация
    'user': PremiumEmoji('user', 'профиль', '5870994129244131212', '👤'),
    'user_profile_custom': PremiumEmoji('user_profile_custom', 'профиль кастом', '5395327733867781641', '👤'),
    'user_name': PremiumEmoji('user_name', 'имя', '6032693626394382504', '👤'),
    'user_id': PremiumEmoji('user_id', 'id', '5884366771913233289', '👤'),
    'main_history': PremiumEmoji('main_history', 'история главное меню', '5936143551854285132', '📊'),
    'main_support': PremiumEmoji('main_support', 'поддержка главное меню', '6037421444789440735', '💬'),
    'users': PremiumEmoji('users', 'люди', '5870772616305839506', '👥'),
    'user_ok': PremiumEmoji('user_ok', 'человек и галочка', '5891207662678317861', '👤'),
    'user_x': PremiumEmoji('user_x', 'человек и крестик', '5893192487324880883', '👤'),
    'support': PremiumEmoji('support', 'поддержка', '6039422865189638057', '📣'),
    'heart': PremiumEmoji('heart', 'сердце', '5397688101864775657', '❤️'),

    # Действия
    'check': PremiumEmoji('check', 'галочка', '5870633910337015697', '✅'),
    'close': PremiumEmoji('close', 'крестик', '5870657884844462243', '❌'),
    'verify_no': PremiumEmoji('verify_no', 'верификация нет', '5774077015388852135', '❌'),
    'edit': PremiumEmoji('edit', 'карандаш', '5870676941614354370', '🖋'),
    'write': PremiumEmoji('write', 'писать', '5870753782874246579', '✍'),
    'trash': PremiumEmoji('trash', 'мусор', '5870875489362513438', '🗑'),
    'hide': PremiumEmoji('hide', 'скрыть', '6037243349675544634', '👁'),
    'search': PremiumEmoji('search', 'поиск', '5395420530931176225', '🔍'),
    'warning': PremiumEmoji('warning', 'предупреждение', '6028435952299413210', 'ℹ'),
    'status_active': PremiumEmoji('status_active', 'активен', '5267342325536806377', '🟢'),
    'status_inactive': PremiumEmoji('status_inactive', 'неактивен', '5267020014011043930', '🔴'),
    'terms_accept': PremiumEmoji('terms_accept', 'принять', '5395809191111731601', '☑️'),
    'terms_reject': PremiumEmoji('terms_reject', 'отклонить', '5395355500831349857', '❌'),
    'currency_usd': PremiumEmoji('currency_usd', 'доллар', '5362044683671321793', '💸'),
    'currency_eur': PremiumEmoji('currency_eur', 'евро', '5361662556136029065', '💸'),
    'currency_rub': PremiumEmoji('currency_rub', 'рубли', '5364057605993936943', '💸'),
    'currency_uah': PremiumEmoji('currency_uah', 'гривны', '5364290973041965030', '💸'),
    'link': PremiumEmoji('link', 'ссылка', '5769289093221454192', '🔗'),

    # Навигация
    'arrow_up': PremiumEmoji('arrow_up', 'отправить', '5963103826075456248', '⬆'),
    'arrow_down': PremiumEmoji('arrow_down', 'вниз', '5395424508070896153', '⬇️'),
    'arrow_left': PremiumEmoji('arrow_left', 'назад', '5395686483896083473', '⬅️'),
    'arrow_right': PremiumEmoji('arrow_right', 'вперед', '5395518301566708410', '➡️'),

    # Контент/файлы
    'folder': PremiumEmoji('folder', 'файл', '5870528606328852614', '📁'),
    'doc': PremiumEmoji('doc', 'документ', '5870528606328852614', '📁'),
    'media': PremiumEmoji('media', 'медиа', '6035128606563241721', '🖼'),
    'pin': PremiumEmoji('pin', 'геометка', '6042011682497106307', '📍'),

    # Финансы/сделки
    'wallet': PremiumEmoji('wallet', 'кошелек', '5769126056262898415', '👛'),
    'money': PremiumEmoji('money', 'деньги', '5904462880941545555', '🪙'),
    'money_send': PremiumEmoji('money_send', 'отправить деньги', '5890848474563352982', '🪙'),
    'money_recv': PremiumEmoji('money_recv', 'принять деньги', '5879814368572478751', '🏧'),
    'deals_today': PremiumEmoji('deals_today', 'сделок сегодня', '5938492039971737551', '💼'),
    'exchange': PremiumEmoji('exchange', 'статистика', '5870921681735781843', '📊'),
    'growth': PremiumEmoji('growth', 'рост', '5870930636742595124', '📊'),
    'tag': PremiumEmoji('tag', 'биржи', '5886285355279193209', '🏷'),
    'gift': PremiumEmoji('gift', 'подарок', '6032644646587338669', '🎁'),
    'sparkles': PremiumEmoji('sparkles', 'искры', '5395832697467736494', '✨'),

    # Безопасность
    'lock_primary': PremiumEmoji('lock_primary', 'замок закрытый', '6037249452824072506', '🔒'),
    'lock_secondary': PremiumEmoji('lock_secondary', 'замок открытый', '6037496202990194718', '🔓'),

    # Совместимость со структурой проекта
    'desktop': PremiumEmoji('desktop', 'бот', '6030400221232501136', '🤖'),
    'archives': PremiumEmoji('archives', 'история', '5870921681735781843', '📊'),
    'archives_alt': PremiumEmoji('archives_alt', 'витрина', '5870930636742595124', '📊'),
    'card': PremiumEmoji('card', 'карта', '5904462880941545555', '🪙'),
    'storm': PremiumEmoji('storm', 'сигнал', '5345906554510012647', '🔄'),
    'sprout': PremiumEmoji('sprout', 'идея', '5870764288364252592', '🙂'),

    # Биржи (кастомный пак)
    'binance': PremiumEmoji('binance', 'binance', '5420232672964275159', '🛒'),
    'bybit': PremiumEmoji('bybit', 'bybit', '5433900293987261516', '🌐'),
    'okx': PremiumEmoji('okx', 'okx', '5330122223279688389', '🌐'),
    'bitget': PremiumEmoji('bitget', 'bitget', '5210909599183432611', '🤑'),
    'kucoin': PremiumEmoji('kucoin', 'kucoin', '5400190921042063893', '💰'),
    'mexc': PremiumEmoji('mexc', 'mexc', '5402258956385024488', '🌋'),
    'coinbase': PremiumEmoji('coinbase', 'coinbase', '5309885449777485908', '🌐'),
    'coinmarketcap': PremiumEmoji('coinmarketcap', 'coinmarketcap', '5321415104799988799', '🪙'),
    'bingx': PremiumEmoji('bingx', 'bingx', '5341482708130353305', '💰'),
}


EXCHANGE_ICONS: dict[str, str] = {
    'binance': 'binance',
    'bybit': 'bybit',
    'okx': 'okx',
    'bitget': 'bitget',
    'kucoin': 'kucoin',
    'mexc': 'mexc',
    'coinbase': 'coinbase',
    'coinmarketcap': 'coinmarketcap',
    'bingx': 'bingx',
}


def icon_id(key: str) -> str:
    return EMOJI[key].emoji_id


def exchange_icon_id(exchange: str) -> str:
    return icon_id(EXCHANGE_ICONS[exchange.lower()])


def _utf16_len(value: str) -> int:
    return len(value.encode('utf-16-le')) // 2


def build_text_with_custom_emoji(parts: Iterable[tuple[str | None, str]]) -> tuple[str, list[MessageEntity]]:
    text = ''
    entities: list[MessageEntity] = []

    for key, chunk in parts:
        if key:
            em = EMOJI[key]
            offset = _utf16_len(text)
            text += em.fallback
            entities.append(
                MessageEntity(
                    type='custom_emoji',
                    offset=offset,
                    length=_utf16_len(em.fallback),
                    custom_emoji_id=em.emoji_id,
                )
            )
            if chunk and not chunk.startswith('\n'):
                text += ' '
        text += chunk

    return text, entities
