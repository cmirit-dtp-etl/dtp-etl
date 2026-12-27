from datetime import datetime
from core.models import DtpRecord, DtpCardSchema, ParticipantSchema

class DtpTransformer:
    """Stateless-преобразователь карточек ДТП из формата API в записи для БД."""

    DEFAULT_PARENT_REGION = "Вологодская область"
    DEFAULT_TAGS = ("Дорожно-транспортные происшествия",)

    @classmethod
    def transform(cls, cards: list[DtpCardSchema]) -> list[DtpRecord]:
        return [cls.transform_one(card) for card in cards]

    @classmethod
    def transform_one(cls, card: DtpCardSchema) -> DtpRecord:
        dt = cls._parse_datetime(card.date_dtp, card.time)
        participants = cls._parse_participants(card)
        severity, easy, hard, death = cls._parse_severity(card.dead_count, participants)

        return DtpRecord(
            lon=card.lon,
            lat=card.lat,
            id=card.id,
            tags=list(cls.DEFAULT_TAGS),
            light=card.light,
            region=card.region,
            scheme=card.scheme,
            address=cls._parse_address(card),
            weather=card.weather,
            category=card.category,
            datetime=dt,
            severity=severity,
            dead_count=card.dead_count,
            injured_count=card.injured_count,
            parent_region=cls.DEFAULT_PARENT_REGION,
            participants_count=card.participants_count,
            participant_categories=cls._parse_participant_categories(participants),
            mounth=str(dt.month),
            day=str(dt.isoweekday()),
            houre=dt.hour,
            year=dt.year,
            easy=easy,
            hard=hard,
            death=death,
        )

    @staticmethod
    def _parse_datetime(date_str: str, time_str: str) -> datetime:
        return datetime.strptime(f"{date_str} {time_str}", "%d.%m.%Y %H:%M")

    @staticmethod
    def _parse_address(card: DtpCardSchema) -> str:
        parts = [p.strip() for p in (card.np, card.street, card.house) if p and p.strip()]
        return ", ".join(parts)

    @staticmethod
    def _parse_participants(card: DtpCardSchema) -> list[ParticipantSchema]:
        participants = list(card.uch_info)
        for vehicle in card.ts_info:
            participants.extend(vehicle.ts_uch)
        return participants

    @staticmethod
    def _parse_severity(
        dead_count: int,
        participants: list[ParticipantSchema],
    ) -> tuple[str, int, int, int]:
        if dead_count > 0:
            return "С погибшими", 0, 0, 1
        if any("стационар" in p.s_t.lower() for p in participants):
            return "Тяжёлый", 0, 1, 0
        return "Легкий", 1, 0, 0

    @staticmethod
    def _parse_participant_categories(participants: list[ParticipantSchema]) -> list[str]:
        categories = ["Все участники"]
        if any(p.kt_uch == "Пешеход" for p in participants):
            categories.append("Пешеходы")
        if any(p.kt_uch == "Велосипедист" for p in participants):
            categories.append("Велосипедисты")
        return categories
