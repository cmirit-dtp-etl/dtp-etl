from pydantic import AliasPath, BaseModel, ConfigDict, Field
from dataclasses import dataclass
from datetime import datetime, date


class BaseGibddModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ParticipantSchema(BaseGibddModel):
    kt_uch: str = ""
    s_t: str = ""


class VehicleSchema(BaseGibddModel):
    ts_uch: list[ParticipantSchema] = Field(default_factory=list)


class DtpCardSchema(BaseGibddModel):
    """Модель ДТП-карточки в исходном виде"""
    id: int = Field(alias="empt_number")
    date_dtp: str
    time: str
    lon: float = Field(alias="coord_l")
    lat: float = Field(alias="coord_w")
    category: str = Field(alias="dtpv")
    participants_count: int = Field(alias="k_uch")
    dead_count: int = Field(alias="pog")
    injured_count: int = Field(alias="ran")
    scheme: str = Field(default="", alias="s_dtp")
    region: str = Field(alias="district")

    np: str = ""
    street: str = ""
    house: str = ""

    light: str = Field(default="", validation_alias=AliasPath("dor_usl", "osv"))
    weather: list[str] = Field(default_factory=list, validation_alias=AliasPath("dor_usl", "spog"))

    ts_info: list[VehicleSchema] = Field(default_factory=list)
    uch_info: list[ParticipantSchema] = Field(default_factory=list)
    

class GibddResponseSchema(BaseModel):
    """Модель ответа от API"""
    model_config = ConfigDict(extra="ignore")

    countcard: int = Field(
        validation_alias=AliasPath(
            "results", "region_list", 0, "pok_list", 0, "result", 0, "countcard"
        )
    )
    info_dtp: list[DtpCardSchema] = Field(
        default_factory=list,
        validation_alias=AliasPath(
            "results", "region_list", 0, "pok_list", 0, "result", 0, "dtpcardlist", "info_dtp"
        ),
    )

@dataclass(slots=True)
class DtpRecord:
    """Модель ДТП в нормализованном виде для вставки в БД"""

    lon: float | None
    lat: float | None
    id: int
    tags: list[str]
    light: str
    region: str
    scheme: str
    address: str
    weather: list[str]
    category: str
    datetime: datetime
    severity: str
    dead_count: int
    injured_count: int
    parent_region: str
    participants_count: int
    participant_categories: list[str]
    mounth: str
    day: str
    houre: int
    year: int
    easy: int
    hard: int
    death: int


@dataclass(frozen=True)
class DateRange:
    """Замкнутый интервал дат [start, end]."""
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError(f"start {self.start} > end {self.end}")


@dataclass(frozen=True)
class YearMonth:
    """Месяц — единица работы ETL (API отдаёт данные по месяцам)."""
    year: int
    month: int

    def __post_init__(self) -> None:
        if not (1 <= self.month <= 12):
            raise ValueError(f"month must be 1..12, got {self.month}")