from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator


# ============================================================
# Целевая модель — нормализованная карточка ДТП.
# Возвращается из DTPClient.fetch_dtp_cards().
# ============================================================
class DTPCard(BaseModel):
    """Нормализованная карточка ДТП (результат Extract)."""

    model_config = ConfigDict(extra="ignore")

    # ----- Таблица 1: прямое копирование / фиксированные значения -----
    dead_count: int
    injured_count: int
    participants_count: int
    category: str
    scheme: str
    light: str
    weather: list[str]
    tags: list[str] = Field(
        default_factory=lambda: ["Дорожно-транспортные происшествия"]
    )
    parent_region: str = "Вологодская область"

    # ----- Таблица 2: вычисляемые поля -----
    datetime: datetime | None = None
    geom: str | None = None  # WKT: "POINT(lon lat)"
    region: str = ""
    address: str = ""
    severity: str = ""
    easy: int = 0
    hard: int = 0
    death: int = 0
    mouth: int | None = None
    day: int | None = None
    year: int | None = None
    houre: int | None = None
    participant_categories: list[str] = Field(
        default_factory=lambda: ["Все участники"]
    )

    @classmethod
    def from_raw(cls, raw: "RawDTPCard") -> "DTPCard":
        info = raw.info_dtp

        # --- datetime ---
        d_date: datetime | None = None
        if info.date_dtp:
            try:
                d_date = datetime.strptime(info.date_dtp, "%d.%m.%Y")
            except ValueError:
                d_date = None

        dt_value: datetime | None = d_date
        if d_date is not None and info.time:
            try:
                t = datetime.strptime(info.time, "%H:%M").time()
                dt_value = datetime.combine(d_date.date(), t)
            except ValueError:
                dt_value = d_date

        # --- geom (WKT, порядок lon lat) ---
        geom: str | None = None
        if info.coord_w is not None and info.coord_l is not None:
            geom = f"POINT({info.coord_l} {info.coord_w})"

        # --- region: np, если не пуст, иначе district ---
        region = info.np if info.np else info.district

        # --- address: np + street + house, пропуская пустые части ---
        address_parts = [p for p in (info.np, info.street, info.house) if p]
        address = ", ".join(address_parts)

        # --- severity / flags ---
        # В JSON отсутствует «характер ранений», поэтому при ran > 0
        # выставляем "Тяжёлый" по умолчанию. Точную классификацию
        # ("Тяжёлый" vs "Лёгкий") уточнить у заказчика (TODO).
        if info.pog > 0:
            severity = "С погибшими"
        elif info.ran > 0:
            severity = "Тяжёлый"
        else:
            severity = ""

        easy = 1 if severity == "Лёгкий" else 0
        hard = 1 if severity == "Тяжёлый" else 0
        death = 1 if info.pog > 0 else 0

        # --- дата/время по частям ---
        mouth = d_date.month if d_date else None
        day = d_date.day if d_date else None
        year = d_date.year if d_date else None

        houre: int | None = None
        if info.time:
            try:
                houre = datetime.strptime(info.time, "%H:%M").hour
            except ValueError:
                houre = None

        # --- participant_categories ---
        cats: set[str] = {"Все участники"}
        for tc in info.ts_uch:
            if tc.kt_uch:
                cats.add(tc.kt_uch)
        for uc in info.uch_info:
            if uc.kt_uch:
                cats.add(uc.kt_uch)
        others = sorted(c for c in cats if c != "Все участники")
        participant_categories = ["Все участники", *others]

        return cls(
            dead_count=info.pog,
            injured_count=info.ran,
            participants_count=info.k_uch,
            category=info.dtpv,
            scheme=info.s_dtp,
            light=info.dor_usl.osv,
            weather=list(info.dor_usl.spog),
            datetime=dt_value,
            geom=geom,
            region=region,
            address=address,
            severity=severity,
            easy=easy,
            hard=hard,
            death=death,
            mouth=mouth,
            day=day,
            year=year,
            houre=houre,
            participant_categories=participant_categories,
        )


# ============================================================
# Сырые модели HTTP-ответа.
# Сохраняют все поля из JSON, нужные обеим таблицам dtp.docx.
# ============================================================
class RawDorUsl(BaseModel):
    """Блок dor_usl из info_dtp."""

    model_config = ConfigDict(extra="ignore")

    osv: str = ""
    spog: list[str] = Field(default_factory=list)

    @field_validator("osv", mode="before")
    @classmethod
    def _osv_to_str(cls, value: Any) -> str:
        return "" if value is None else str(value)

    @field_validator("spog", mode="before")
    @classmethod
    def _spog_to_list(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value] if value else []
        if isinstance(value, list):
            return [str(item) for item in value if item is not None]
        return [str(value)]


class RawTsUch(BaseModel):
    """Элемент ts_uch[] (участник ТС)."""

    model_config = ConfigDict(extra="ignore")

    kt_uch: str = ""

    @field_validator("kt_uch", mode="before")
    @classmethod
    def _to_str(cls, value: Any) -> str:
        return "" if value is None else str(value)


class RawUchInfo(BaseModel):
    """Элемент uch_info[] (участник ДТП)."""

    model_config = ConfigDict(extra="ignore")

    kt_uch: str = ""

    @field_validator("kt_uch", mode="before")
    @classmethod
    def _to_str(cls, value: Any) -> str:
        return "" if value is None else str(value)


class RawInfoDTP(BaseModel):
    """Сырой объект info_dtp из HTTP-ответа API."""

    model_config = ConfigDict(extra="ignore")

    # --- Таблица 1 ---
    pog: int = 0
    ran: int = 0
    k_uch: int = 0
    dtpv: str = ""
    s_dtp: str = ""
    dor_usl: RawDorUsl = Field(default_factory=RawDorUsl)

    # --- Таблица 2 ---
    date_dtp: str = ""
    time: str = ""
    coord_w: float | None = None
    coord_l: float | None = None
    np: str = ""
    district: str = ""
    street: str = ""
    house: str = ""
    ts_uch: list[RawTsUch] = Field(default_factory=list)
    uch_info: list[RawUchInfo] = Field(default_factory=list)

    @field_validator("pog", "ran", "k_uch", mode="before")
    @classmethod
    def _to_int(cls, value: Any) -> int:
        if value is None or value == "":
            return 0
        return int(value)

    @field_validator("dtpv", "s_dtp", "date_dtp", "time",
                     "np", "district", "street", "house", mode="before")
    @classmethod
    def _to_str(cls, value: Any) -> str:
        return "" if value is None else str(value)

    @field_validator("coord_w", "coord_l", mode="before")
    @classmethod
    def _to_float(cls, value: Any) -> float | None:
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @field_validator("ts_uch", "uch_info", mode="before")
    @classmethod
    def _to_list(cls, value: Any) -> list[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        return [value]


class RawDTPCard(BaseModel):
    """Сырая карточка ДТП: объект с вложенным info_dtp."""

    model_config = ConfigDict(extra="ignore")

    info_dtp: RawInfoDTP


# ============================================================
# Схема HTTP-ответа: список сырых карточек ДТП.
# ============================================================
class DTPResponse(RootModel[list[RawDTPCard]]):
    """Ответ API: JSON-массив карточек ДТП."""

    pass