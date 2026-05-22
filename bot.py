"""
Основной файл Telegram-бота для мониторинга фриланс-бирж.

Команды:
  /start  — запускает фоновый мониторинг
  /stop   — останавливает мониторинг
  /status — показывает статус и время последней проверки
"""

import asyncio
import logging
import sys
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.enums import ParseMode

import config
from parsers import KworkParser, FreelancerRuParser, matches_keywords, Order
from storage import load_seen_ids, add_seen_id

# ---------------------------------------------------------------------------
# Логирование
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Глобальное состояние
# ---------------------------------------------------------------------------

# Хранит задачу фонового мониторинга (asyncio.Task)
monitoring_task: asyncio.Task | None = None

# Время последней успешной проверки
last_check_time: datetime | None = None

# Множество уже виденных ID заказов
seen_ids: set[str] = load_seen_ids()

# ---------------------------------------------------------------------------
# Инициализация бота
# ---------------------------------------------------------------------------

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

# ---------------------------------------------------------------------------
# Форматирование уведомления
# ---------------------------------------------------------------------------

EXCHANGE_ICONS = {
    "Kwork": "🟢",
    "Freelancer.ru": "🔵",
}

def format_notification(order: Order) -> str:
    """Формирует текст уведомления о новом заказе."""
    icon = EXCHANGE_ICONS.get(order.exchange, "🔔")
    return (
        f"🔔 <b>Новый заказ!</b>\n\n"
        f"{icon} <b>Биржа:</b> {order.exchange}\n"
        f"📝 <b>Название:</b> {order.title}\n"
        f"💰 <b>Бюджет:</b> {order.budget}\n"
        f"🔗 <b>Ссылка:</b> {order.url}"
    )

# ---------------------------------------------------------------------------
# Фоновый мониторинг
# ---------------------------------------------------------------------------

async def run_monitoring(chat_id: int) -> None:
    """
    Основной цикл мониторинга.
    Запускается как asyncio-задача.
    """
    global last_check_time, seen_ids

    parsers = [
        KworkParser(),
        FreelancerRuParser(),
    ]

    logger.info("▶️  Мониторинг запущен")

    while True:
        logger.info("🔍 Начинаю проверку бирж...")
        new_count = 0

        for parser in parsers:
            exchange_name = parser.__class__.__name__.replace("Parser", "")
            try:
                # Парсинг выполняем в отдельном потоке, чтобы не блокировать event loop
                orders = await asyncio.get_event_loop().run_in_executor(
                    None, parser.fetch
                )

                for order in orders:
                    # Пропускаем уже виденные
                    if order.id in seen_ids:
                        continue

                    # Фильтруем по ключевым словам
                    if not matches_keywords(order, config.KEYWORDS):
                        add_seen_id(seen_ids, order.id)
                        continue

                    # Отправляем уведомление
                    try:
                        await bot.send_message(
                            chat_id=chat_id,
                            text=format_notification(order),
                            parse_mode=ParseMode.HTML,
                            disable_web_page_preview=True,
                        )
                        logger.info(
                            f"✅ [{order.exchange}] Отправлен заказ: {order.title[:60]}"
                        )
                        new_count += 1
                    except Exception as e:
                        logger.error(f"Ошибка отправки сообщения: {e}")

                    # Помечаем как виденный после успешной отправки
                    add_seen_id(seen_ids, order.id)

                    # Небольшая пауза между сообщениями
                    await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"[{exchange_name}] Неожиданная ошибка: {e}")

        last_check_time = datetime.now()
        logger.info(
            f"✔️  Проверка завершена. Новых подходящих заказов: {new_count}. "
            f"Следующая проверка через {config.CHECK_INTERVAL // 60} мин."
        )

        try:
            await asyncio.sleep(config.CHECK_INTERVAL)
        except asyncio.CancelledError:
            logger.info("⏹️  Мониторинг остановлен")
            break

# ---------------------------------------------------------------------------
# Обработчики команд
# ---------------------------------------------------------------------------

@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    global monitoring_task

    # Разрешаем работу только для администратора
    if message.from_user.id != config.ADMIN_CHAT_ID:
        await message.answer("⛔ Доступ запрещён.")
        return

    if monitoring_task and not monitoring_task.done():
        await message.answer(
            "ℹ️ Мониторинг уже запущен!\n"
            "Используй /status для проверки состояния."
        )
        return

    monitoring_task = asyncio.create_task(
        run_monitoring(chat_id=message.chat.id)
    )

    await message.answer(
        "✅ <b>Мониторинг запущен!</b>\n\n"
        f"🔍 Биржи: Kwork.ru, Freelancer.ru\n"
        f"⏱ Интервал проверки: каждые {config.CHECK_INTERVAL // 60} минут\n\n"
        "Ты получишь уведомление при появлении новых подходящих заказов.\n\n"
        "Команды:\n"
        "🔴 /stop — остановить мониторинг\n"
        "📊 /status — проверить статус",
        parse_mode=ParseMode.HTML,
    )
    logger.info(f"Мониторинг запущен пользователем {message.from_user.id}")


@dp.message(Command("stop"))
async def cmd_stop(message: Message) -> None:
    global monitoring_task

    if message.from_user.id != config.ADMIN_CHAT_ID:
        await message.answer("⛔ Доступ запрещён.")
        return

    if not monitoring_task or monitoring_task.done():
        await message.answer("ℹ️ Мониторинг и так не запущен.")
        return

    monitoring_task.cancel()
    try:
        await monitoring_task
    except asyncio.CancelledError:
        pass

    monitoring_task = None

    await message.answer(
        "⏹️ <b>Мониторинг остановлен.</b>\n\n"
        "Используй /start для возобновления.",
        parse_mode=ParseMode.HTML,
    )
    logger.info(f"Мониторинг остановлен пользователем {message.from_user.id}")


@dp.message(Command("status"))
async def cmd_status(message: Message) -> None:
    if message.from_user.id != config.ADMIN_CHAT_ID:
        await message.answer("⛔ Доступ запрещён.")
        return

    is_running = monitoring_task is not None and not monitoring_task.done()
    status_icon = "🟢 Работает" if is_running else "🔴 Остановлен"

    if last_check_time:
        last_check_str = last_check_time.strftime("%d.%m.%Y %H:%M:%S")
    else:
        last_check_str = "Проверок ещё не было"

    await message.answer(
        f"📊 <b>Статус мониторинга</b>\n\n"
        f"Состояние: {status_icon}\n"
        f"⏱ Интервал: каждые {config.CHECK_INTERVAL // 60} минут\n"
        f"🕐 Последняя проверка: {last_check_str}\n"
        f"📋 Просмотрено заказов: {len(seen_ids)}\n\n"
        f"<b>Биржи:</b>\n"
        f"  🟢 Kwork.ru\n"
        f"  🔵 Freelancer.ru\n\n"
        f"<b>Ключевые слова:</b>\n"
        f"  {', '.join(config.KEYWORDS[:8])}...",
        parse_mode=ParseMode.HTML,
    )


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "🤖 <b>Бот мониторинга фриланс-бирж</b>\n\n"
        "<b>Команды:</b>\n"
        "▶️ /start — запустить мониторинг\n"
        "⏹ /stop — остановить мониторинг\n"
        "📊 /status — статус и время последней проверки\n"
        "❓ /help — эта справка\n\n"
        "<b>Мониторируемые биржи:</b>\n"
        "• Kwork.ru\n"
        "• Freelancer.ru\n\n"
        "<b>Фильтрация по ключевым словам:</b>\n"
        "сайт, лендинг, telegram bot, автоматизация, парсер, python и др.",
        parse_mode=ParseMode.HTML,
    )

# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

async def main() -> None:
    logger.info("🚀 Запуск бота...")
    logger.info(f"📋 Загружено {len(seen_ids)} просмотренных заказов")
    logger.info(f"👤 Admin ID: {config.ADMIN_CHAT_ID}")

    # Запускаем polling
    await dp.start_polling(bot, allowed_updates=["message"])


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Бот остановлен вручную")
