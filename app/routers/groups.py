"""Öğrenci ve danışman ana sayfaları, grup ve proje işlemleri (FR-02, FR-07, FR-08)."""

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app import services, task_services
from app.database import get_db
from app.deps import current_user, flash, redirect, render, require_role
from app.models import User
from app.models.enums import UserRole

router = APIRouter()


def student_page(request: Request, db: Session, user: User, error: str | None = None):
    """Öğrenci sayfası: grubu varsa bilgileri, yoksa oluşturma ve katılma formları."""
    group = services.get_student_group(db, user.id)
    context = {
        "user": user,
        "group": group,
        "advisors": [] if group else services.list_advisors(db),
        "open_groups": [] if group else services.list_open_groups(db),
        "error": error,
    }
    return render(request, "student.html", context, status_code=400 if error else 200)


@router.get("/student")
def student_home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.student)
    return student_page(request, db, user)


@router.post("/groups")
def create_group(
    request: Request,
    name: str = Form(""),
    advisor_id: int = Form(0),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.student)
    try:
        services.create_group(db, user, name, advisor_id)
    except services.ServiceError as exc:
        return student_page(request, db, user, error=str(exc))
    return redirect("/student")


@router.post("/groups/join")
def join_group(
    request: Request,
    group_id: int = Form(0),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.student)
    try:
        services.join_group(db, user, group_id)
    except services.ServiceError as exc:
        return student_page(request, db, user, error=str(exc))
    return redirect("/student")


@router.post("/project")
def save_project(
    request: Request,
    title: str = Form(""),
    description: str = Form(""),
    db: Session = Depends(get_db),
):
    """Öğrenci grubunun proje başlığını ve açıklamasını kaydeder (FR-08)."""
    user = current_user(request, db)
    require_role(user, UserRole.student)
    try:
        task_services.save_project(db, user, title, description)
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect("/student")


@router.get("/advisor")
def advisor_home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.advisor)
    groups = services.list_advisor_groups(db, user.id)
    return render(request, "advisor.html", {"user": user, "groups": groups})
