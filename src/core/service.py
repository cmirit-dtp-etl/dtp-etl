import time
from dataclasses import dataclass, field
from datetime import date

from core.errors import DomainError
from core.interfaces import Fetcher, Repository
from core.models import YearMonth
from core.transform import DtpTransformer
from core.consts import DEFAULT_IMPORT_MONTH, DEFAULT_IMPORT_YEAR

@dataclass(frozen=True)
class SyncResult:
    processed: int
    months: list[YearMonth] = field(default_factory=list)


class ETLService:
    def __init__(self, fetcher: Fetcher, repo: Repository):
        self._fetcher = fetcher
        self._repo = repo

    def run(self, today: date | None = None) -> SyncResult:
        """Автоинкремент: с месяца после MAX(datetime) до прошлого месяца."""
        today = today or date.today()
        last_date = self._repo.get_last_date()       # date | None
        months = self.plan(last_date, today)          # list[YearMonth]
        return self._execute(months)

    def run_range(self, start_date: date, end_date: date) -> SyncResult:
        """Загрузить произвольный диапазон дат (месяцы от start_date до end_date).

        start_date/end_date — границы диапазона (date).
        Месяцы: от месяца start_date до месяца end_date включительно.
        """
        if start_date > end_date:
            raise ValueError(f"start_date {start_date} > end_date {end_date}")

        start = YearMonth(start_date.year, start_date.month)
        end = YearMonth(end_date.year, end_date.month)
        months = self._months_between(start, end)
        return self._execute(months)

    def run_month(self, year: int, month: int) -> SyncResult:
        """Загрузить конкретный месяц целиком (без get_date_range)."""
        return self._execute([YearMonth(year, month)])


    def _execute(self, months: list[YearMonth]) -> SyncResult:
        if not months:
            print("Nothing to upload")
            return SyncResult(processed=0, months=[])

        started = time.monotonic()

        date_from = date(months[0].year, months[0].month, 1) if months else None
        date_to = date(months[-1].year, months[-1].month, 1) if months else None
        journal_id = self._repo.journal_start(date_from, date_to) 

        print(f"start: {len(months)} month(s), {date_from}..{date_to}")

        processed = 0
        try:
            for ym in months:
                cards = self._fetcher.fetch_month(ym.year, ym.month)   # list[DtpCardSchema]
                records = DtpTransformer.transform(cards)               # list[DtpRecord]
                processed += self._repo.insert_many(records)           # int
        except DomainError as e:
            duration_ms = int((time.monotonic() - started) * 1000)
            status = "partial" if processed > 0 else "failed"
            self._repo.journal_finish(
                journal_id,
                status=status,
                processed=processed,
                ranges_count=len(months),
                error=str(e),
                duration_ms=duration_ms,
            )
            print(f"sync {status}: processed={processed}/{len(months)}, error={e}")
            raise
        finally:
            self._fetcher.close()

        duration_ms = int((time.monotonic() - started) * 1000)
        self._repo.journal_finish(
            journal_id,
            status="success",
            processed=processed,
            ranges_count=len(months),
            duration_ms=duration_ms,
        )
        print(f"done: processed={processed}, duration={duration_ms}ms")
        return SyncResult(processed=processed, months=months)

    def plan(self, last_date: date | None, today: date) -> list[YearMonth]:
        """Месяцы для загрузки: start = last_date + 1 месяц, end = прошлый месяц."""

        if last_date is not None and (last_date.year, last_date.month) == (today.year, today.month):
            return []
        
        end = self._prev_month(today)

        if last_date is None:
            start = self._default_start_month()
        else:
            start = self._next_month(last_date)

        if (start.year, start.month) > (end.year, end.month):
            return []

        return self._months_between(start, end)

    # ---------- helpers ----------
    @staticmethod
    def _default_start_month() -> YearMonth:
        return YearMonth(DEFAULT_IMPORT_YEAR, DEFAULT_IMPORT_MONTH)

    @staticmethod
    def _prev_month(d: date) -> YearMonth:
        if d.month == 1:
            return YearMonth(d.year - 1, 12)
        return YearMonth(d.year, d.month - 1)

    @staticmethod
    def _next_month(d: date) -> YearMonth:
        if d.month == 12:
            return YearMonth(d.year + 1, 1)
        return YearMonth(d.year, d.month + 1)

    @staticmethod
    def _months_between(start: YearMonth, end: YearMonth) -> list[YearMonth]:
        out: list[YearMonth] = []
        cur = start
        while (cur.year, cur.month) <= (end.year, end.month):
            out.append(cur)
            cur = ETLService._next_month(date(cur.year, cur.month, 1))
        return out