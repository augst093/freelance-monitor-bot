"""
Конфигурация бота — загрузка переменных из .env файла.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# Токен Telegram-бота
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# ID администратора (куда отправлять уведомления)
ADMIN_CHAT_ID: int = int(os.getenv("ADMIN_CHAT_ID", "0"))

# Интервал проверки в секундах (по умолчанию 600 = 10 минут)
CHECK_INTERVAL: int = int(os.getenv("CHECK_INTERVAL", "600"))

# Файл для хранения просмотренных ID
SEEN_IDS_FILE: str = "seen_ids.json"

# Ключевые слова для фильтрации заказов
KEYWORDS: list[str] = [
    "сайт",
    "лендинг",
    "landing page",
    "landing",
    "website",
    "телеграм бот",
    "telegram bot",
    "телеграм-бот",
    "tg бот",
    "tg bot",
    "автоматизация",
    "автоматизировать",
    "автоматизации",
    "парсер",
    "парсинг",
    "скрипт",
    "python",
    "питон",
]

# Проверка обязательных переменных
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN не задан в .env файле!")

if not ADMIN_CHAT_ID:
    raise ValueError("❌ ADMIN_CHAT_ID не задан в .env файле!")
