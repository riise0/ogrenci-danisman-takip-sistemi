"""Görüşme sayfaları: danışman saat açar, öğrenci talep eder, danışman karar verir (FR-03)."""

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app import meeting_services, services
from app.database import get_db
from app.deps import current_user, flash, redirect, render, require_role
from app.models.enums import UserRole
from app.timeutil import parse_local

router = APIRouter()


@router.get("/student/meetings")
def student_meetings(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.student)
    group = services.get_student_group(db, user.id)
    context = {
        "user": user,
        "group": group,
        "slots": meeting_services.list_available_slots(db, group.advisor_id) if group else [],
        "meetings": meeting_services.list_group_meetings(db, group.id) if group else [],
    }
    return render(request, "student_meetings.html", context)


@router.post("/meetings")
def request_meeting(
    request: Request,
    slot_id: int = Form(0),
    topic: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.student)
    try:
        meeting_services.request_meeting(db, user, slot_id, topic)
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect("/student/meetings")


@router.get("/advisor/meetings")
def advisor_meetings(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.advisor)
    context = {
        "user": user,
        "slots": meeting_services.list_advisor_slots(db, user.id),
        "meetings": meeting_services.list_advisor_meetings(db, user.id),
    }
    return render(request, "advisor_meetings.html", context)


@router.post("/advisor/slots")
def add_slot(
    request: Request,
    starts_at: str = Form(""),
    ends_at: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.advisor)
    try:
        meeting_services.add_slot(db, user, parse_local(starts_at), parse_local(ends_at))
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect("/advisor/meetings")


@router.post("/meetings/{meeting_id}/decision")
def decide_meeting(
    request: Request,
    meeting_id: int,
    decision: str = Form(""),
    note: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.advisor)
    try:
        meeting_services.decide_meeting(db, user, meeting_id, decision == "approve", note)
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect("/advisor/meetings")
