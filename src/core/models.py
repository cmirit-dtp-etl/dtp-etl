from pydantic import AliasPath, BaseModel, ConfigDict, Field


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
