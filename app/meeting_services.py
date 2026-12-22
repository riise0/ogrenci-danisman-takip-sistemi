"""İş kuralları: görüşme saatleri ve görüşme talepleri (FR-03)."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services
from app.models import ConsultantMeeting, ConsultantMeetingTime, User
from app.models.enums import MeetingStatus, SlotStatus, UserRole
from app.services import ServiceError
from app.timeutil import as_utc, now_utc


def add_slot(db: Session, advisor: User, starts_at: datetime, ends_at: datetime) -> ConsultantMeetingTime:
    """Danışman uygun olduğu bir görüşme saati ekler."""
    if advisor.role != UserRole.advisor:
        raise ServiceError("Görüşme saatini yalnızca danışmanlar ekleyebilir.")
    if ends_at <= starts_at:
        raise ServiceError("Bitiş saati başlangıç saatinden sonra olmalıdır.")
    if starts_at <= now_utc():
        raise ServiceError("Geçmiş bir saat eklenemez.")
    # İki aralık, biri diğeri bitmeden başlıyorsa çakışır; uç uca saatler çakışmaz.
    for slot in list_advisor_slots(db, advisor.id):
        if as_utc(slot.starts_at) < ends_at and starts_at < as_utc(slot.ends_at):
            raise ServiceError("Bu saat, eklediğiniz başka bir saatle çakışıyor.")

    slot = ConsultantMeetingTime(advisor_id=advisor.id, starts_at=starts_at, ends_at=ends_at)
    db.add(slot)
    db.commit()
    return slot


def list_advisor_slots(db: Session, advisor_id: int) -> list[ConsultantMeetingTime]:
    return list(
        db.scalars(
            select(ConsultantMeetingTime)
            .where(ConsultantMeetingTime.advisor_id == advisor_id)
            .order_by(ConsultantMeetingTime.starts_at)
        )
    )


def list_available_slots(db: Session, advisor_id: int) -> list[ConsultantMeetingTime]:
    """Öğrencinin seçebileceği saatler: uygun durumda ve henüz geçmemiş olanlar."""
    return [
        slot
        for slot in list_advisor_slots(db, advisor_id)
        if slot.status == SlotStatus.available and as_utc(slot.starts_at) > now_utc()
    ]


def request_meeting(db: Session, student: User, slot_id: int, topic: str) -> ConsultantMeeting:
    """Öğrenci, danışmanının uygun bir saati için görüşme talebi oluşturur."""
    group = services.get_student_group(db, student.id)
    if student.role != UserRole.student or group is None:
        raise ServiceError("Görüşme talebi için önce bir gruba üye olmalısınız.")

    slot = db.get(ConsultantMeetingTime, slot_id)
    if slot is None or slot.advisor_id != group.advisor_id:
        raise ServiceError("Seçilen saat danışmanınıza ait değil.")
    if slot.status != SlotStatus.available or as_utc(slot.starts_at) <= now_utc():
        raise ServiceError("Seçilen saat uygun değil.")

    meeting = ConsultantMeeting(
        slot_id=slot.id,
        group_id=group.id,
        requested_by=student.id,
        topic=topic.strip() or None,
    )
    # Aynı saate ikinci bir talep gelmesin diye saat kapatılır.
    slot.status = SlotStatus.unavailable
    db.add(meeting)
    db.commit()
    return meeting


def decide_meeting(
    db: Session, advisor: User, meeting_id: int, approve: bool, note: str = ""
) -> ConsultantMeeting:
    """Danışman talebi onaylar ya da reddeder. Reddedilirse saat yeniden açılır."""
    meeting = db.get(ConsultantMeeting, meeting_id)
    if meeting is None or meeting.slot.advisor_id != advisor.id:
        raise ServiceError("Bu görüşme talebi size ait değil.")
    if meeting.status != MeetingStatus.pending:
        raise ServiceError("Bu talep zaten sonuçlandırılmış.")

    meeting.status = MeetingStatus.approved if approve else MeetingStatus.rejected
    meeting.decision_note = note.strip() or None
    meeting.decided_at = now_utc()
    if not approve:
        meeting.slot.status = SlotStatus.available
    db.commit()
    return meeting


def list_group_meetings(db: Session, group_id: int) -> list[ConsultantMeeting]:
    return list(
        db.scalars(
            select(ConsultantMeeting)
            .join(ConsultantMeetingTime)
            .where(ConsultantMeeting.group_id == group_id)
            .order_by(ConsultantMeetingTime.starts_at)
        )
    )


def list_advisor_meetings(db: Session, advisor_id: int) -> list[ConsultantMeeting]:
    return list(
        db.scalars(
            select(ConsultantMeeting)
            .join(ConsultantMeetingTime)
            .where(ConsultantMeetingTime.advisor_id == advisor_id)
            .order_by(ConsultantMeetingTime.starts_at)
        )
    )
