"""Sayfaların ortak kullandığı yardımcılar: şablonlar ve oturumdaki kullanıcı."""

from pathlib import Path

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.models import User
from app.models.enums import UserRole

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def current_user(request: Request, db: Session) -> User | None:
    """Oturum çerezindeki kullanıcıyı döndürür; giriş yapılmamışsa None."""
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    return db.get(User, user_id)


def redirect(url: str) -> RedirectResponse:
    """Form gönderiminden sonra başka sayfaya yönlendirir."""
    return RedirectResponse(url, status_code=303)


def home_url(user: User) -> str:
    """Kullanıcının rolüne uygun ana sayfa (FR-01)."""
    return "/student" if user.role == UserRole.student else "/advisor"
