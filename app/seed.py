"""Gösterim için örnek hesaplar ve bir grup oluşturur.

Çalıştırma:  python -m app.seed
Tekrar çalıştırmak güvenlidir; var olan kayıtları yeniden eklemez.
"""

from sqlalchemy import select

from app import services
from app.database import SessionLocal
from app.models import User
from app.models.enums import UserRole
from app.security import hash_password

# Yalnızca yerel gösterim içindir; gerçek bir ortamda kullanılmaz.
DEMO_PASSWORD = "Deneme123!"

DEMO_USERS = [
    ("Ayşe Yılmaz", "ayse.yilmaz@example.com", UserRole.advisor),
    ("Ali Demir", "ali.demir@example.com", UserRole.student),
    ("Zeynep Kaya", "zeynep.kaya@example.com", UserRole.student),
]


def main() -> None:
    with SessionLocal() as db:
        users = {}
        for full_name, email, role in DEMO_USERS:
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = services.register_user(db, full_name, email, DEMO_PASSWORD, role)
            else:
                # Elle eklenmiş kayıtların şifresini giriş yapılabilir hale getirir.
                user.password_hash = hash_password(DEMO_PASSWORD)
                db.commit()
            users[email] = user

        advisor = users["ayse.yilmaz@example.com"]
        ali = users["ali.demir@example.com"]
        zeynep = users["zeynep.kaya@example.com"]
        if services.get_student_group(db, ali.id) is None:
            group = services.create_group(db, ali, "Grup 1", advisor.id)
            if services.get_student_group(db, zeynep.id) is None:
                services.join_group(db, zeynep, group.id)

    print("Örnek hesaplar hazır (şifre: app/seed.py içindeki DEMO_PASSWORD):")
    for full_name, email, role in DEMO_USERS:
        print(f"  {role.value:8} {email}  ({full_name})")


if __name__ == "__main__":
    main()
