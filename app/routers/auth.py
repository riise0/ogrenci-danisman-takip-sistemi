"""Kayıt, giriş ve çıkış sayfaları (FR-01)."""

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.deps import current_user, home_url, redirect, templates
from app.models.enums import UserRole

router = APIRouter()


@router.get("/")
def root(request: Request, db: Session = Depends(get_db)):
    """Giriş yapılmışsa rol sayfasına, yapılmamışsa giriş sayfasına yönlendirir."""
    user = current_user(request, db)
    return redirect(home_url(user) if user else "/login")


@router.get("/register")
def register_form(request: Request):
    return templates.TemplateResponse(request, "register.html", {"error": None})


@router.post("/register")
def register(
    request: Request,
    full_name: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    role: str = Form("student"),
    db: Session = Depends(get_db),
):
    try:
        user_role = UserRole(role)
        user = services.register_user(db, full_name, email, password, user_role)
    except (ValueError, services.ServiceError) as exc:
        message = str(exc) if isinstance(exc, services.ServiceError) else "Geçersiz rol."
        return templates.TemplateResponse(
            request, "register.html", {"error": message}, status_code=400
        )
    request.session["user_id"] = user.id
    return redirect(home_url(user))


@router.get("/login")
def login_form(request: Request):
    return templates.TemplateResponse(request, "login.html", {"error": None})


@router.post("/login")
def login(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    user = services.authenticate(db, email, password)
    if user is None:
        return templates.TemplateResponse(
            request, "login.html", {"error": "E-posta veya şifre hatalı."}, status_code=401
        )
    request.session["user_id"] = user.id
    return redirect(home_url(user))


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect("/login")
