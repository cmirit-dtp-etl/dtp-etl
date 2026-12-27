import psycopg

from core.errors import StorageError
from core.models import DtpRecord
from datetime import date

class DtpRepository:
    """Postgres-репозиторий для ДТП и журнала импортов."""

    def __init__(self, conn: psycopg.Connection):
        self._conn = conn

    def get_last_date(self) -> date | None:
        """Последняя дата ДТП: MAX(datetime) из DTP. None — если таблица пустая."""
        try:
            with self._conn.cursor() as cur:
                cur.execute('SELECT MAX("datetime") FROM "public"."DTP"')
                row = cur.fetchone()
                start_date = row[0] if row else None
        except psycopg.Error as e:
            raise StorageError(f"get_date_range failed: {e}") from e

        if start_date is None:
            return None
        return start_date.date()

    def insert_many(self, records: list[DtpRecord]) -> int:
        """Вставка пакета ДТП, транзакция за месяц"""
        if not records:
            return 0

        rows = [
            (
                r.id, r.lon, r.lat,
                r.tags, r.light, r.region, r.scheme, r.address,
                r.weather, r.category, r.datetime, r.severity,
                r.dead_count, r.injured_count, r.parent_region,
                r.participants_count, r.participant_categories,
                r.mounth, r.day, r.houre, r.year,
                r.easy, r.hard, r.death,
            )
            for r in records
        ]

        try:
            with self._conn.cursor() as cur:
                cur.executemany(
                    '''
                    INSERT INTO "public"."DTP" (
                        "id", "geom", "tags", "light", "region", "scheme",
                        "address", "weather", "category", "datetime", "severity",
                        "dead_count", "injured_count", "parent_region",
                        "participants_count", "participant_categories",
                        "mounth", "day", "houre", "year", "easy", "hard", "death"
                    )
                    VALUES (
                        %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326),
                        %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ''',
                    rows,
                )
            self._conn.commit()
            return len(records)
        except psycopg.Error as e:
            self._conn.rollback()
            raise StorageError(f"insert_many failed: {e}") from e

    def journal_start(self, date_from, date_to) -> int:
        """Создать запись журнала со status='running'. Вернуть id."""
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO sync_journal (status, date_from, date_to) "
                    "VALUES ('running', %s, %s) RETURNING id",
                    (date_from, date_to),
                )
                journal_id = cur.fetchone()[0]
            self._conn.commit()
            return journal_id
        except psycopg.Error as e:
            self._conn.rollback()
            raise StorageError(f"journal_start failed: {e}") from e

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
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    "UPDATE sync_journal "
                    "SET finished_at = now(), status = %s, processed = %s, "
                    "ranges_count = %s, error = %s, duration_ms = %s "
                    "WHERE id = %s",
                    (status, processed, ranges_count, error, duration_ms, journal_id),
                )
            self._conn.commit()
        except psycopg.Error as e:
            self._conn.rollback()
            raise StorageError(f"journal_finish failed: {e}") from e