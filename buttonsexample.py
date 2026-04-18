import asyncio
import sqlite3
import os
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_IDS = [int(id) for id in os.getenv('ADMIN_IDS', '').split(',') if id]

# Инициализация бота и диспетчера (новый синтаксис для aiogram 3.7.0+)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())


# Функция для отправки сообщения с новыми параметрами кнопок напрямую через Telegram API
async def send_message_with_styled_buttons(chat_id: int, text: str, reply_markup: dict):
    """
    Отправка сообщения напрямую через Telegram API для поддержки
    новых параметров: style и icon_custom_emoji_id
    """
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "reply_markup": reply_markup
    }

    # Создаем connector с отключенной проверкой SSL (для исправления ошибки на macOS)
    connector = aiohttp.TCPConnector(ssl=False)

    async with aiohttp.ClientSession(connector=connector) as session:
        async with session.post(url, json=payload) as response:
            return await response.json()


# Инициализация БД
def init_db():
    conn = sqlite3.connect('loyalty_bot.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance INTEGER DEFAULT 0,
            loyalty_status TEXT DEFAULT 'inactive',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


# Функции для работы с БД
def add_user(user_id: int, username: str):
    conn = sqlite3.connect('loyalty_bot.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)', (user_id, username))
    conn.commit()
    conn.close()


def get_user_balance(user_id: int):
    conn = sqlite3.connect('loyalty_bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else 0


def update_loyalty_status(user_id: int, status: str):
    conn = sqlite3.connect('loyalty_bot.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET loyalty_status = ? WHERE user_id = ?', (status, user_id))
    conn.commit()
    conn.close()


# Клавиатура выбора темы (Reply Keyboard) с СТИЛЯМИ и ПРЕМИУМ ЭМОДЗИ
def get_theme_keyboard():
    """
    Возвращает Reply клавиатуру с цветными кнопками и премиум эмодзи
    через новый Telegram Bot API
    """
    keyboard = {
        "keyboard": [
            [
                {
                    "text": "Default"
                }
            ],
            [
                {
                    "text": "Blue",
                    "style": "primary",  # Синяя кнопка
                    "icon_custom_emoji_id": "5373141891321699086"  # 😎
                },
                {
                    "text": "Red",
                    "style": "danger",  # Красная кнопка
                    "icon_custom_emoji_id": "5370810157871667232"  # 😱
                },
                {
                    "text": "Green",
                    "style": "success",  # Зеленая кнопка
                    "icon_custom_emoji_id": "5471984997361523302"  # 👌
                }
            ]
        ],
        "resize_keyboard": True
    }
    return keyboard


# Inline клавиатура с loyalty карточкой (используя новый API)
def get_loyalty_keyboard():
    # Создаем кнопки с новыми параметрами style и icon_custom_emoji_id
    keyboard = {
        "inline_keyboard": [
            [
                {
                    "text": "View my balance",
                    "callback_data": "view_balance"
                }
            ],
            [
                {
                    "text": "Unlock exclusive offers",
                    "callback_data": "unlock_offers",
                    "style": "primary",
                    "icon_custom_emoji_id": "5773677501825945508"
                }
            ],
            [
                {
                    "text": "Cancel",
                    "callback_data": "cancel",
                    "style": "danger",
                    "icon_custom_emoji_id": "5210952531676504517"
                },
                {
                    "text": "Renew",
                    "callback_data": "renew",
                    "style": "success",
                    "icon_custom_emoji_id": "5310076249404621168"
                }
            ]
        ]
    }
    return keyboard


# Команда /start
# Команда /start
@dp.message(Command('start'))
async def cmd_start(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name

    # Добавляем пользователя в БД
    add_user(user_id, username)

    # Текст приветственного сообщения
    text = (
        "You can renew your loyalty card now to keep enjoying exclusive discounts, "
        "faster service, and tasty surprises."
    )

    # Исправление SSL ошибки на macOS
    connector = aiohttp.TCPConnector(ssl=False)

    async with aiohttp.ClientSession(connector=connector) as session:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

        # 1. Отправляем сообщение с Inline кнопками
        payload_inline = {
            "chat_id": message.chat.id,
            "text": text,
            "parse_mode": "HTML",
            "reply_markup": get_loyalty_keyboard()  # Inline кнопки
        }
        await session.post(url, json=payload_inline)

        # 2. Отправляем сообщение с Reply клавиатурой (БЕЗ удаления)
        payload_reply = {
            "chat_id": message.chat.id,
            "text": "🎨",  # Понятный текст
            "reply_markup": get_theme_keyboard()  # Reply клавиатура с цветами
        }
        await session.post(url, json=payload_reply)


# Команда /admin (только для админов)
@dp.message(Command('admin'))
async def cmd_admin(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("✖️ У вас нет доступа к этой команде")
        return

    conn = sqlite3.connect('loyalty_bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM users')
    total_users = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM users WHERE loyalty_status = "active"')
    active_users = cursor.fetchone()[0]
    conn.close()

    text = (
        f"<b>📊 Статистика бота</b>\n\n"
        f"👥 Всего пользователей: {total_users}\n"
        f"✔️ Активных карт: {active_users}"
    )

    await message.answer(text)


# Обработчик кнопки "View my balance"
@dp.callback_query(F.data == "view_balance")
async def process_view_balance(callback: CallbackQuery):
    user_id = callback.from_user.id
    balance = get_user_balance(user_id)

    await callback.answer(f"Ваш баланс: {balance} баллов", show_alert=True)


# Обработчик кнопки "Unlock exclusive offers"
@dp.callback_query(F.data == "unlock_offers")
async def process_unlock_offers(callback: CallbackQuery):
    text = (
        "<b>🎁 Эксклюзивные предложения</b>\n\n"
        "✔️ Скидка 15% на все товары\n"
        "✔️ Бесплатная доставка\n"
        "✔️ Приоритетное обслуживание\n"
        "✔️ Бонусы за каждую покупку"
    )

    await callback.message.answer(text)
    await callback.answer()


# Обработчик кнопки "Cancel"
@dp.callback_query(F.data == "cancel")
async def process_cancel(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("✖️ Действие отменено")


# Обработчик кнопки "Renew"
@dp.callback_query(F.data == "renew")
async def process_renew(callback: CallbackQuery):
    user_id = callback.from_user.id
    update_loyalty_status(user_id, 'active')

    await callback.answer("✔️ Ваша карта успешно продлена!", show_alert=True)

    # Используем прямой API для отправки сообщения с custom emoji
    success_text = (
        "<b>✔️ Поздравляем!</b>\n\n"
        "Ваша loyalty карта успешно продлена <tg-emoji emoji-id=\"5285430309720966085\">👍</tg-emoji>\n"
        "Теперь вы можете пользоваться всеми преимуществами!"
    )

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": callback.message.chat.id,
        "text": success_text,
        "parse_mode": "HTML"
    }

    # Исправление SSL ошибки на macOS
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        await session.post(url, json=payload)


# Обработчик выбора темы
@dp.message(F.text.in_(["Default", "Blue", "Red", "Green"]))
async def process_theme_selection(message: Message):
    theme_map = {
        "Default": "стандартная",
        "Blue": "синяя",
        "Red": "красная",
        "Green": "зеленая"
    }

    theme_name = theme_map.get(message.text, "стандартная")

    # Отправляем через прямой API для поддержки Reply клавиатуры с стилями
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": message.chat.id,
            "text": f"✔️ Выбрана {theme_name} тема!",
            "reply_markup": get_theme_keyboard()
        }
        await session.post(url, json=payload)


# Обработчик всех остальных сообщений
@dp.message()
async def echo_message(message: Message):
    # Отправляем через прямой API для поддержки Reply клавиатуры с стилями
    connector = aiohttp.TCPConnector(ssl=False)
    async with aiohttp.ClientSession(connector=connector) as session:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": message.chat.id,
            "text": "Используйте /start для начала работы с ботом",
            "reply_markup": get_theme_keyboard()
        }
        await session.post(url, json=payload)


# Главная функция
async def main():
    init_db()
    print("👤 Создатель: t.me/fuck_zaza")
    await dp.start_polling(bot)


if __name__ == '__main__':
    asyncio.run(main())