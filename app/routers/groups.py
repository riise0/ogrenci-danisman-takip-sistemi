"""Öğrenci ve danışman sayfaları, grup oluşturma ve gruba katılma (FR-02, FR-07, FR-08)."""

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.deps import current_user, redirect, templates
from app.models import User
from app.models.enums import UserRole

router = APIRouter()


def require_role(user: User | None, role: UserRole) -> None:
    """Kullanıcının rolü sayfaya uygun değilse erişimi engeller (FR-07)."""
    if user is None or user.role != role:
        raise HTTPException(status_code=403, detail="Bu sayfaya erişim yetkiniz yok.")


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
    return templates.TemplateResponse(
        request, "student.html", context, status_code=400 if error else 200
    )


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


@router.get("/advisor")
def advisor_home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.advisor)
    groups = services.list_advisor_groups(db, user.id)
    return templates.TemplateResponse(request, "advisor.html", {"user": user, "groups": groups})
