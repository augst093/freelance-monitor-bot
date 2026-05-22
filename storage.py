"""
Модуль для хранения просмотренных ID заказов.
Использует JSON-файл для персистентного хранения между перезапусками.
"""

import json
import logging
import os
from config import SEEN_IDS_FILE

logger = logging.getLogger(__name__)


def load_seen_ids() -> set[str]:
    """Загружает уже просмотренные ID из JSON-файла."""
    if not os.path.exists(SEEN_IDS_FILE):
        return set()
    try:
        with open(SEEN_IDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data)
    except (json.JSONDecodeError, IOError) as e:
        logger.error(f"Ошибка чтения файла seen_ids: {e}")
        return set()


def save_seen_ids(seen_ids: set[str]) -> None:
    """Сохраняет просмотренные ID в JSON-файл."""
    try:
        with open(SEEN_IDS_FILE, "w", encoding="utf-8") as f:
            json.dump(list(seen_ids), f, ensure_ascii=False, indent=2)
    except IOError as e:
        logger.error(f"Ошибка записи файла seen_ids: {e}")


def add_seen_id(seen_ids: set[str], order_id: str) -> None:
    """Добавляет ID в множество и сохраняет на диск."""
    seen_ids.add(order_id)
    save_seen_ids(seen_ids)
