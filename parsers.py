"""
Парсеры для фриланс-бирж.

Содержит классы:
- KworkParser  — парсинг kwork.ru
- FreelancerRuParser — парсинг freelancer.ru
"""

import logging
import time
import re
from dataclasses import dataclass
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Единый User-Agent для всех запросов
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

REQUEST_TIMEOUT = 20  # секунд


@dataclass
class Order:
    """Структура одного заказа с биржи."""
    id: str           # Уникальный идентификатор (биржа + id)
    title: str        # Название заказа
    budget: str       # Бюджет (если указан)
    url: str          # Прямая ссылка
    exchange: str     # Название биржи


# ---------------------------------------------------------------------------
# Kwork.ru
# ---------------------------------------------------------------------------

class KworkParser:
    """
    Парсер раздела «Хочу заказать» на kwork.ru.
    Использует публичный HTML-эндпоинт без авторизации.
    """

    BASE_URL = "https://kwork.ru/projects"

    def fetch(self) -> list[Order]:
        """Получает список заказов со страницы Kwork."""
        orders: list[Order] = []
        try:
            resp = requests.get(
                self.BASE_URL,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            orders = self._parse(resp.text)
            logger.info(f"[Kwork] Получено {len(orders)} заказов")
        except requests.RequestException as e:
            logger.warning(f"[Kwork] Ошибка запроса: {e}")
        return orders

    def _parse(self, html: str) -> list[Order]:
        soup = BeautifulSoup(html, "lxml")
        orders: list[Order] = []

        # Карточки заказов на kwork.ru/projects
        cards = soup.select("div.wants-card")
        if not cards:
            # Резервный селектор
            cards = soup.select("article.project-card")

        for card in cards:
            try:
                order = self._parse_card(card)
                if order:
                    orders.append(order)
            except Exception as e:
                logger.debug(f"[Kwork] Ошибка парсинга карточки: {e}")

        return orders

    def _parse_card(self, card) -> Optional[Order]:
        # Ссылка и ID
        link_tag = (
            card.select_one("a.wants-card__header-title")
            or card.select_one("a.project-card__title")
            or card.select_one("h2 a")
            or card.select_one("a[href*='/projects/']")
        )
        if not link_tag:
            return None

        href = link_tag.get("href", "")
        if not href:
            return None

        url = href if href.startswith("http") else f"https://kwork.ru{href}"

        # Извлекаем числовой ID из URL
        match = re.search(r"/projects/(\d+)", url)
        raw_id = match.group(1) if match else url
        order_id = f"kwork_{raw_id}"

        title = link_tag.get_text(strip=True)
        if not title:
            return None

        # Бюджет
        budget_tag = (
            card.select_one(".wants-card__price")
            or card.select_one(".project-card__price")
            or card.select_one("[class*='price']")
        )
        budget = budget_tag.get_text(strip=True) if budget_tag else "Не указан"

        return Order(
            id=order_id,
            title=title,
            budget=budget,
            url=url,
            exchange="Kwork",
        )


# ---------------------------------------------------------------------------
# Freelancer.ru
# ---------------------------------------------------------------------------

class FreelancerRuParser:
    """
    Парсер раздела «Проекты» на freelancer.ru.
    """

    BASE_URL = "https://freelancer.ru/projects/"

    def fetch(self) -> list[Order]:
        """Получает список проектов с freelancer.ru."""
        orders: list[Order] = []
        try:
            resp = requests.get(
                self.BASE_URL,
                headers=HEADERS,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            orders = self._parse(resp.text)
            logger.info(f"[Freelancer.ru] Получено {len(orders)} проектов")
        except requests.RequestException as e:
            logger.warning(f"[Freelancer.ru] Ошибка запроса: {e}")
        return orders

    def _parse(self, html: str) -> list[Order]:
        soup = BeautifulSoup(html, "lxml")
        orders: list[Order] = []

        # Основные карточки проектов
        cards = (
            soup.select("div.project-list__item")
            or soup.select("div.b-post")
            or soup.select("article.project")
            or soup.select("li.projects-list__item")
        )

        for card in cards:
            try:
                order = self._parse_card(card)
                if order:
                    orders.append(order)
            except Exception as e:
                logger.debug(f"[Freelancer.ru] Ошибка парсинга карточки: {e}")

        return orders

    def _parse_card(self, card) -> Optional[Order]:
        # Ссылка
        link_tag = (
            card.select_one("a.project-list__title")
            or card.select_one("h2 a")
            or card.select_one("h3 a")
            or card.select_one("a.b-post__title")
            or card.select_one("a[href*='/projects/']")
        )
        if not link_tag:
            return None

        href = link_tag.get("href", "")
        if not href:
            return None

        url = href if href.startswith("http") else f"https://freelancer.ru{href}"

        # Числовой ID из URL
        match = re.search(r"/projects/(\d+)", url)
        raw_id = match.group(1) if match else url
        order_id = f"flru_{raw_id}"

        title = link_tag.get_text(strip=True)
        if not title:
            return None

        # Бюджет
        budget_tag = (
            card.select_one(".project-list__price")
            or card.select_one(".b-post__price")
            or card.select_one("[class*='price']")
            or card.select_one("[class*='budget']")
        )
        budget = budget_tag.get_text(strip=True) if budget_tag else "Не указан"
        # Убираем лишние пробелы и переносы
        budget = " ".join(budget.split())

        return Order(
            id=order_id,
            title=title,
            budget=budget,
            url=url,
            exchange="Freelancer.ru",
        )


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def matches_keywords(order: Order, keywords: list[str]) -> bool:
    """
    Проверяет, содержит ли заказ хотя бы одно из ключевых слов.
    Поиск ведётся в названии заказа без учёта регистра.
    """
    text = order.title.lower()
    return any(kw.lower() in text for kw in keywords)
