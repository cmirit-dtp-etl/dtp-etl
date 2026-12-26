from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

import requests
from pydantic import ValidationError

from models import DTPCard, DTPResponse, RawDTPCard, RawInfoDTP

logger = logging.getLogger(__name__)

_MONTH_RE = re.compile(r"^(0[1-9]|1[0-2])\.\d{4}$")


class DTPClientError(RuntimeError):
    """Базовая ошибка клиента ГИБДД."""


class DTPResponseValidationError(DTPClientError):
    """Ответ API не прошёл валидацию Pydantic."""


class DTPClient:
    """
    Клиент для получения карточек ДТП с API ГИБДД.

    :param api_url: базовый URL API, например "stat.гибдд.рф"
                    (схему https:// можно не указывать — добавится сама).
    :param max_404_attempts: общее число попыток при 404.
                             По ТЗ обычно 2: первый 404, второй 200.
    :param timeout: таймаут одного HTTP-запроса, сек.
    :param retry_delay: пауза между попытками при 404, сек.
    :param session: опциональная requests.Session (для тестов/моков).
    :param console_output: печатать ли полученные карточки в консоль.
    """

    def __init__(
        self,
        api_url: str,
        max_404_attempts: int = 2,
        *,
        timeout: float = 30.0,
        retry_delay: float = 1.0,
        session: requests.Session | None = None,
        console_output: bool = True,
    ) -> None:
        if not api_url:
            raise ValueError("api_url must not be empty")
        if max_404_attempts < 1:
            raise ValueError("max_404_attempts must be >= 1")

        base_url = api_url.rstrip("/")
        if not re.match(r"^https?://", base_url):
            base_url = f"https://{base_url}"

        self.api_url: str = base_url
        self.max_404_attempts: int = max_404_attempts
        self.timeout: float = timeout
        self.retry_delay: float = retry_delay
        self._session: requests.Session = session or requests.Session()
        self.console_output: bool = console_output

        self.current_month: str | None = None

    def set_current_month(self, month: str) -> None:
        """Установить текущий месяц в формате MM.YYYY."""
        if not _MONTH_RE.match(month):
            raise ValueError("month must be in format MM.YYYY, e.g. '10.2026'")
        self.current_month = month

    def fetch_dtp_cards(self, month: str | None = None) -> list[DTPCard]:
        """
        Получить карточки ДТП за месяц.

        :param month: месяц в формате "MM.YYYY". Если не передан —
                      используется self.current_month.
        :return: список нормализованных карточек DTPCard.
        :raises DTPClientError: при сетевой ошибке / невалидном ответе.
        :raises requests.HTTPError: при не-404 HTTP-ошибке.
        """
        if month is None:
            if self.current_month is None:
                raise ValueError(
                    "month is not passed and current_month is not set"
                )
            month = self.current_month
        else:
            self.set_current_month(month)

        url = self._build_cards_url(month)

        for attempt in range(1, self.max_404_attempts + 1):
            try:
                response = self._session.get(url, timeout=self.timeout)
            except requests.RequestException as exc:
                logger.error(
                    "Ошибка HTTP-запроса к ГИБДД за %s: %s", month, exc
                )
                raise DTPClientError(
                    f"HTTP request failed for month {month}"
                ) from exc

            if response.status_code == 404:
                logger.warning(
                    "ГИБДД вернул 404 за %s, попытка %s/%s",
                    month,
                    attempt,
                    self.max_404_attempts,
                )
                if attempt < self.max_404_attempts:
                    time.sleep(self.retry_delay)
                    continue
                logger.warning(
                    "После %s попыток 404 за %s. Считаем, что данных нет.",
                    self.max_404_attempts,
                    month,
                )
                if self.console_output:
                    print(
                        f"[DTPClient] За {month} данных нет "
                        f"(404 после {self.max_404_attempts} попыток)."
                    )
                return []

            if response.status_code >= 400:
                logger.error(
                    "ГИБДД вернул HTTP %s за %s: %s",
                    response.status_code,
                    month,
                    response.text[:500],
                )
                response.raise_for_status()

            payload = self._response_json(response, month)
            return self._parse_payload(payload, month)

        return []

    # ------------------------------------------------------------------
    # Внутренние методы
    # ------------------------------------------------------------------
    def _build_cards_url(self, month: str) -> str:
        """
        Собрать URL запроса карточек за месяц.

        Если api_url содержит placeholder ``{month}`` — используется он.
        Иначе применяется шаблон: ``{api_url}/api/dtp/{month}``.
        """
        if "{month}" in self.api_url:
            return self.api_url.format(month=month)
        return f"{self.api_url}/api/dtp/{month}"

    @staticmethod
    def _response_json(response: requests.Response, month: str) -> Any:
        try:
            return response.json()
        except ValueError as exc:
            logger.error(
                "Некорректный JSON от ГИБДД за %s: %s",
                month,
                response.text[:500],
            )
            raise DTPResponseValidationError(
                f"Invalid JSON response for month {month}"
            ) from exc

    def _parse_payload(self, payload: Any, month: str) -> list[DTPCard]:
        try:
            raw_cards = self._extract_raw_cards(payload)
            cards = [DTPCard.from_raw(raw) for raw in raw_cards]
        except (ValidationError, DTPResponseValidationError) as exc:
            logger.error(
                "Ошибка валидации ответа ГИБДД за %s: %s", month, exc
            )
            raise DTPResponseValidationError(
                f"Response validation failed for month {month}"
            ) from exc

        if self.console_output:
            self._print_cards(cards, month)

        return cards

    def _print_cards(self, cards: list[DTPCard], month: str) -> None:
        """Печать полученных карточек в консоль."""
        if not cards:
            print(f"[DTPClient] За {month} карточек ДТП не найдено.")
            return

        print(f"[DTPClient] Получено карточек ДТП за {month}: {len(cards)}")
        for idx, card in enumerate(cards, start=1):
            print(f"--- Карточка #{idx} ---")
            print(
                json.dumps(
                    card.model_dump(mode="json"),
                    ensure_ascii=False,
                    indent=2,
                )
            )

    @staticmethod
    def _extract_raw_cards(payload: Any) -> list[RawDTPCard]:
        """
        Привести ответ API к списку RawDTPCard.

        Основная форма — JSON-массив карточек (DTPResponse).
        Дополнительно поддержаны обёртки, встречающиеся у ГИБДД:
        - dict с ключами cards/items/data/dtp/results;
        - dict с info_dtp: list;
        - одиночный info_dtp-объект.
        """
        if isinstance(payload, list):
            return DTPResponse.model_validate(payload).root

        if isinstance(payload, dict):
            for key in ("cards", "items", "data", "dtp", "results"):
                value = payload.get(key)
                if isinstance(value, list):
                    return DTPResponse.model_validate(value).root

            if "info_dtp" in payload:
                info = payload["info_dtp"]
                if isinstance(info, list):
                    return [
                        RawDTPCard(info_dtp=RawInfoDTP.model_validate(item))
                        for item in info
                    ]
                return [RawDTPCard.model_validate(payload)]

            if any(k in payload for k in ("pog", "ran", "k_uch", "dtpv")):
                return [
                    RawDTPCard(info_dtp=RawInfoDTP.model_validate(payload))
                ]

        raise DTPResponseValidationError(
            "Unsupported response structure: expected list of DTP cards "
            "or dict with info_dtp"
        )