"""Tarih ve saat yardımcıları. Veritabanında tüm saatler UTC olarak tutulur."""

from datetime import datetime, timezone

from app.services import ServiceError


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Veritabanından okunan saati UTC'ye çevirir. Saat dilimi yoksa UTC kabul edilir."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def parse_local(text: str) -> datetime:
    """Formdan gelen "2026-12-22T14:00" biçimindeki yerel saati UTC'ye çevirir."""
    try:
        local = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ServiceError("Geçerli bir tarih ve saat girin.") from exc
    return local.astimezone(timezone.utc)


def format_local(value: datetime | None) -> str:
    """Saati ekranda göstermek için yerel saate çevirir."""
    if value is None:
        return ""
    return as_utc(value).astimezone().strftime("%d.%m.%Y %H:%M")
