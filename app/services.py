"""İş kuralları: kayıt, giriş ve grup işlemleri.

Sayfalar (routers) bu fonksiyonları çağırır. Kurallar tek yerde durduğu için
web arayüzü olmadan da test edilebilir.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import GroupMember, ProjectGroup, User
from app.models.enums import UserRole
from app.models.group import MAX_GROUP_MEMBERS
from app.security import hash_password, verify_password

MIN_PASSWORD_LENGTH = 8


class ServiceError(Exception):
    """Kullanıcıya gösterilecek iş kuralı hatası."""


# ---------- Kayıt ve giriş (FR-01) ----------


def register_user(db: Session, full_name: str, email: str, password: str, role: UserRole) -> User:
    full_name = full_name.strip()
    email = email.strip().lower()

    if not full_name:
        raise ServiceError("Ad soyad boş olamaz.")
    if "@" not in email:
        raise ServiceError("Geçerli bir e-posta adresi girin.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ServiceError(f"Şifre en az {MIN_PASSWORD_LENGTH} karakter olmalıdır.")
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise ServiceError("Bu e-posta adresi zaten kayıtlı.")

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    """E-posta ve şifre doğruysa kullanıcıyı, değilse None döndürür."""
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user
