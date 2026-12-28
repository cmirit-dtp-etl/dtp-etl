import calendar
import sys
from datetime import date

import click
import psycopg

from config import settings
from core.errors import DomainError
from core.extract import DtpFetcher
from core.load import DtpRepository
from core.service import ETLService


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--auto",
    is_flag=True,
    default=False,
    help="Автоинкремент: с месяца после последней даты в БД до прошлого месяца.",
)
@click.option(
    "--month",
    "month_str",
    default=None,
    help="Загрузить конкретный месяц, формат YYYY-MM (например, 2025-01).",
)
@click.option(
    "--from",
    "from_str",
    default=None,
    help="Начало диапазона, формат YYYY-MM (вместе с --to).",
)
@click.option(
    "--to",
    "to_str",
    default=None,
    help="Конец диапазона, формат YYYY-MM (вместе с --from).",
)
def sync(
    auto: bool,
    month_str: str | None,
    from_str: str | None,
    to_str: str | None,
) -> None:
    """Синхронизировать ДТП из API ГИБДД в PostgreSQL.

    --auto — автоинкремент (с месяца после последней даты в БД до прошлого месяца).
    --month YYYY-MM — загрузить конкретный месяц.
    --from YYYY-MM --to YYYY-MM — загрузить диапазон месяцев.
    """
    # валидация опций до подключения к БД
    if auto and (month_str or from_str or to_str):
        raise click.UsageError("--auto несовместим с --month/--from/--to")
    if month_str and (from_str or to_str):
        raise click.UsageError("--month несовместим с --from/--to")
    if bool(from_str) != bool(to_str):
        raise click.UsageError("--from и --to должны быть указаны вместе")
    if not auto and not month_str and not (from_str and to_str):
        raise click.UsageError("укажите --auto, --month или --from/--to")

    conn = psycopg.connect(settings.db_dsn)
    fetcher = DtpFetcher(base_url=settings.api_url)
    try:
        service = ETLService(
            fetcher=fetcher,
            repo=DtpRepository(conn),
        )

        if auto:
            result = service.run()
        elif from_str and to_str:
            start = _parse_year_month_start(from_str)
            end = _parse_year_month_end(to_str)
            if start > end:
                raise click.UsageError(f"--from {from_str} > --to {to_str}")
            result = service.run_range(start, end)
        elif month_str:
            year, month = _parse_year_month(month_str)
            result = service.run_month(year, month)

        click.echo(f"Processed {result.processed} over {len(result.months)} month(s)")

    except DomainError as e:
        click.echo(f"Failed: {e}", err=True)
        sys.exit(1)
    finally:
        fetcher.close()
        conn.close()


def _parse_year_month(s: str) -> tuple[int, int]:
    try:
        year, month = map(int, s.split("-"))
    except ValueError as e:
        raise click.BadParameter(f"ожидается YYYY-MM, получено: {s!r}") from e
    if not (1 <= month <= 12):
        raise click.BadParameter(f"месяц вне 1..12: {month}")
    return year, month


def _parse_year_month_start(s: str) -> date:
    year, month = _parse_year_month(s)
    return date(year, month, 1)


def _parse_year_month_end(s: str) -> date:
    year, month = _parse_year_month(s)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, last_day)


if __name__ == "__main__":
    sync()