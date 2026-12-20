"""Sayfaların ortak kullandığı yardımcılar: şablonlar, oturumdaki kullanıcı ve yetki kontrolü."""

from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.models import User
from app.models.enums import UserRole
from app.timeutil import as_utc, format_local

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")

# Veritabanındaki durum değerlerinin ekranda görünen Türkçe karşılıkları.
LABELS = {
    "available": "Uygun",
    "unavailable": "Dolu",
    "pending": "Onay bekliyor",
    "approved": "Onaylandı",
    "rejected": "Reddedildi",
    "cancelled": "İptal edildi",
    "completed": "Tamamlandı",
    "todo": "Yapılacak",
    "in_progress": "Çalışılıyor",
    "submitted": "Teslim edildi",
    "revision_requested": "Düzeltme istendi",
    "proposed": "Önerildi",
    "active": "Devam ediyor",
    "archived": "Arşivlendi",
}


def label(value) -> str:
    """Bir durum değerini Türkçe etikete çevirir."""
    return LABELS.get(value.value, value.value)


def is_late(submission, task) -> bool:
    """Teslim, görevin son tarihinden sonra mı yapılmış?"""
    return as_utc(submission.submitted_at) > as_utc(task.due_at)


templates.env.filters["dt"] = format_local
templates.env.filters["label"] = label
templates.env.globals["is_late"] = is_late


def current_user(request: Request, db: Session) -> User | None:
    """Oturum çerezindeki kullanıcıyı döndürür; giriş yapılmamışsa None."""
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    return db.get(User, user_id)


def require_role(user: User | None, role: UserRole) -> None:
    """Kullanıcının rolü sayfaya uygun değilse erişimi engeller (FR-07)."""
    if user is None or user.role != role:
        raise HTTPException(status_code=403, detail="Bu sayfaya erişim yetkiniz yok.")


def redirect(url: str) -> RedirectResponse:
    """Form gönderiminden sonra başka sayfaya yönlendirir."""
    return RedirectResponse(url, status_code=303)


def home_url(user: User) -> str:
    """Kullanıcının rolüne uygun ana sayfa (FR-01)."""
    return "/student" if user.role == UserRole.student else "/advisor"


def flash(request: Request, message: str) -> None:
    """Bir sonraki sayfada gösterilmek üzere hata mesajı saklar."""
    request.session["flash"] = message


def render(request: Request, name: str, context: dict, status_code: int = 200):
    """Şablonu çizer; varsa bekleyen hata mesajını sayfaya ekler."""
    flashed = request.session.pop("flash", None)
    if context.get("error") is None:
        context["error"] = flashed
    return templates.TemplateResponse(request, name, context, status_code=status_code)
