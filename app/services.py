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


class AccessError(ServiceError):
    """Kullanıcının yetkisi olmayan bir kayda erişme denemesi (FR-07)."""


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


# ---------- Grup işlemleri (FR-02, FR-08) ----------


def list_advisors(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.role == UserRole.advisor).order_by(User.full_name)))


def get_student_group(db: Session, student_id: int) -> ProjectGroup | None:
    """Öğrencinin üyesi olduğu grup; yoksa None."""
    return db.scalar(
        select(ProjectGroup).join(GroupMember).where(GroupMember.student_id == student_id)
    )


def list_open_groups(db: Session) -> list[ProjectGroup]:
    """Henüz dolmamış (katılınabilir) gruplar."""
    groups = db.scalars(select(ProjectGroup).order_by(ProjectGroup.name))
    return [g for g in groups if len(g.members) < MAX_GROUP_MEMBERS]


def list_advisor_groups(db: Session, advisor_id: int) -> list[ProjectGroup]:
    """Danışmanın sorumlu olduğu gruplar (FR-07)."""
    return list(
        db.scalars(
            select(ProjectGroup).where(ProjectGroup.advisor_id == advisor_id).order_by(ProjectGroup.name)
        )
    )


def _check_student_without_group(db: Session, student: User) -> None:
    if student.role != UserRole.student:
        raise ServiceError("Bu işlemi yalnızca öğrenciler yapabilir.")
    if get_student_group(db, student.id) is not None:
        raise ServiceError("Zaten bir gruba üyesiniz.")


def create_group(db: Session, student: User, name: str, advisor_id: int) -> ProjectGroup:
    """Öğrenci yeni bir grup oluşturur ve ilk üyesi olur."""
    _check_student_without_group(db, student)

    name = name.strip()
    if not name:
        raise ServiceError("Grup adı boş olamaz.")
    advisor = db.get(User, advisor_id)
    if advisor is None or advisor.role != UserRole.advisor:
        raise ServiceError("Geçerli bir danışman seçin.")

    group = ProjectGroup(name=name, advisor_id=advisor.id)
    group.members.append(GroupMember(student_id=student.id))
    db.add(group)
    db.commit()
    return group


def join_group(db: Session, student: User, group_id: int) -> ProjectGroup:
    """Öğrenci var olan bir gruba katılır. Grup doluysa işlem reddedilir (BR-01)."""
    _check_student_without_group(db, student)

    group = db.get(ProjectGroup, group_id)
    if group is None:
        raise ServiceError("Grup bulunamadı.")
    if len(group.members) >= MAX_GROUP_MEMBERS:
        raise ServiceError(f"Grup dolu. Bir grupta en fazla {MAX_GROUP_MEMBERS} öğrenci olabilir.")

    group.members.append(GroupMember(student_id=student.id))
    db.commit()
    return group
