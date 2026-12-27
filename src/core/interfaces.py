from typing import Protocol
from core.models import DtpCardSchema, DtpRecord
from datetime import date

class Fetcher(Protocol):
    """Контракт извлекатора данных"""

    def fetch_month(self, year: int, month: int) -> list[DtpCardSchema]:
        """Загрузить карточки ДТП за конкретный месяц. Возвращает список сырых DtpRecord"""
        ...

    def close():
        ...


class Repository(Protocol):
    """Контракт хранилища ДТП и журнала импортов."""

    def get_last_date(self) -> date | None:
        """Последняя дата ДТП (MAX(datetime) из DTP). None — если таблица пустая."""
        ...

    def upsert_many(self, records: list[DtpRecord]) -> int:
        """Идемпотентная вставка/обновление батча ДТП. Возвращает кол-во записей."""
        ...

    def journal_start(self, date_from: date | None, date_to: date | None) -> int:
        """Создать запись журнала (status='running'). Вернуть id."""
        ...

    def journal_finish(
        self,
        journal_id: int,
        status: str,
        processed: int,
        ranges_count: int,
        error: str | None = None,
        duration_ms: int | None = None,
    ) -> None:
        """Обновить запись журнала (status, processed, ranges_count, error, duration_ms)."""
        ...