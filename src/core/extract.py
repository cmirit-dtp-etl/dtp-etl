import requests
from pydantic import ValidationError

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from core.errors import SourceError
from core.models import GibddResponseSchema, DtpCardSchema
from core.consts import NOT_FOUND_RETRIES

class DtpFetcher:
    """HTTP-адаптер к API ГИБДД. Структурно реализует Fetcher (fetch_month)."""

    def __init__(self, base_url: str, timeout: float = 30.0):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._session = requests.Session()

    # Получение карточек ДТП в сыром виде из API
    def fetch_month(self, year: int, month: int) -> list[DtpCardSchema]:
        response = self._get_month(year, month)
        
        try:
            parsed = GibddResponseSchema.model_validate(response.json())
        except ValidationError as e:
            raise SourceError(f"Response validation failed") from e

        records = parsed.info_dtp
        print(f"fetched {len(records)} cards for {year:04d}-{month:02d}")
        return records

    # Получение ответа от API с повторами при ошибках
    @retry(
        stop=stop_after_attempt(NOT_FOUND_RETRIES),
        wait=wait_exponential(min=3, max=10),
        retry=retry_if_exception_type(SourceError),
        reraise=True,
    )
    def _get_month(self, year: int, month: int) -> requests.Response:
        try:
            resp = self._session.get(
                f"{self._base_url}",
                params={"dat": f"{month}.{year}", "reg": 1119, "pok":1},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            print(f"GET failed: {e}")
            raise SourceError(f"HTTP failed: {e}") from e

    def close(self) -> None:
        self._session.close()