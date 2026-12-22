"""Kayıt, giriş ve grup testleri. Bellek içi SQLite kullanır; PostgreSQL'e dokunmaz."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import services
from app.database import Base, get_db
from app.main import app
from app.models.enums import UserRole
from app.security import hash_password, verify_password

PASSWORD = "gizli-sifre-1"


@pytest.fixture()
def engine():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture()
def db(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture()
def client(engine):
    """Uygulamayı test veritabanına bağlayan sahte tarayıcı."""
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _student(db, email):
    return services.register_user(db, "Öğrenci", email, PASSWORD, UserRole.student)


def _advisor(db, email="hoca@okul.edu.tr"):
    return services.register_user(db, "Danışman", email, PASSWORD, UserRole.advisor)


# ---------- Şifre (NFR-01) ----------


def test_sifre_acik_metin_saklanmaz():
    stored = hash_password(PASSWORD)
    assert PASSWORD not in stored
    assert verify_password(PASSWORD, stored)
    assert not verify_password("yanlis-sifre", stored)


# ---------- Kayıt ve giriş (FR-01) ----------


def test_kayit_ve_dogru_bilgilerle_giris(db):
    user = _student(db, "Ali@Okul.edu.tr")
    assert user.email == "ali@okul.edu.tr"
    assert user.password_hash != PASSWORD
    assert services.authenticate(db, "ali@okul.edu.tr", PASSWORD).id == user.id


def test_yanlis_sifre_ile_giris_yapilamaz(db):
    _student(db, "ali@okul.edu.tr")
    assert services.authenticate(db, "ali@okul.edu.tr", "yanlis-sifre") is None
    assert services.authenticate(db, "yok@okul.edu.tr", PASSWORD) is None


def test_ayni_eposta_ile_ikinci_kayit_reddedilir(db):
    _student(db, "ali@okul.edu.tr")
    with pytest.raises(services.ServiceError):
        _student(db, "ali@okul.edu.tr")


def test_kisa_sifre_reddedilir(db):
    with pytest.raises(services.ServiceError):
        services.register_user(db, "Ali", "ali@okul.edu.tr", "kisa", UserRole.student)


# ---------- Grup (FR-02, FR-08) ----------


def test_ogrenci_grup_olusturur_ve_uyesi_olur(db):
    advisor = _advisor(db)
    student = _student(db, "ali@okul.edu.tr")
    group = services.create_group(db, student, "Grup 1", advisor.id)
    assert services.get_student_group(db, student.id).id == group.id
    assert [m.student_id for m in group.members] == [student.id]


def test_ucuncu_ogrenci_gruba_eklenemez(db):
    advisor = _advisor(db)
    first = _student(db, "a@okul.edu.tr")
    second = _student(db, "b@okul.edu.tr")
    third = _student(db, "c@okul.edu.tr")
    group = services.create_group(db, first, "Grup 1", advisor.id)
    services.join_group(db, second, group.id)
    with pytest.raises(services.ServiceError):
        services.join_group(db, third, group.id)
    assert len(group.members) == 2


def test_ogrenci_ikinci_bir_gruba_giremez(db):
    advisor = _advisor(db)
    first = _student(db, "a@okul.edu.tr")
    second = _student(db, "b@okul.edu.tr")
    services.create_group(db, first, "Grup 1", advisor.id)
    other = services.create_group(db, second, "Grup 2", advisor.id)
    with pytest.raises(services.ServiceError):
        services.join_group(db, first, other.id)


def test_danisman_grup_olusturamaz(db):
    advisor = _advisor(db)
    with pytest.raises(services.ServiceError):
        services.create_group(db, advisor, "Grup 1", advisor.id)


# ---------- Sayfalar (FR-01, FR-07) ----------


def _register(client, email, role):
    return client.post(
        "/register",
        data={"full_name": "Test", "email": email, "password": PASSWORD, "role": role},
        follow_redirects=False,
    )


def test_giris_role_uygun_sayfaya_yonlendirir(client):
    assert _register(client, "ogr@okul.edu.tr", "student").headers["location"] == "/student"
    client.post("/logout")
    assert _register(client, "hoca@okul.edu.tr", "advisor").headers["location"] == "/advisor"
    client.post("/logout")

    response = client.post(
        "/login", data={"email": "ogr@okul.edu.tr", "password": PASSWORD}, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/student"


def test_yanlis_sifrede_hata_mesaji_gosterilir(client):
    _register(client, "ogr@okul.edu.tr", "student")
    client.post("/logout")
    response = client.post("/login", data={"email": "ogr@okul.edu.tr", "password": "yanlis-sifre"})
    assert response.status_code == 401
    assert "E-posta veya şifre hatalı." in response.text


def test_ogrenci_danisman_sayfasina_giremez(client):
    _register(client, "ogr@okul.edu.tr", "student")
    response = client.get("/advisor")
    assert response.status_code == 403
    # DEF-02: ham JSON yerine hata sayfası gösterilir
    assert response.headers["content-type"].startswith("text/html")
    assert "Bu sayfaya erişim yetkiniz yok." in response.text and "Ana sayfaya dön" in response.text


def test_olmayan_adres_hata_sayfasi_gosterir(client):
    response = client.get("/olmayan-sayfa")
    assert response.status_code == 404
    assert "Sayfa bulunamadı" in response.text and "Ana sayfaya dön" in response.text


def test_giris_yapmayan_kullanici_giris_sayfasina_yonlendirilir(client):
    response = client.get("/student", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_ogrenci_sayfadan_grup_olusturur_ve_gorur(client):
    _register(client, "hoca@okul.edu.tr", "advisor")
    client.post("/logout")
    _register(client, "ogr@okul.edu.tr", "student")

    page = client.get("/student")
    assert "Yeni grup oluştur" in page.text

    client.post("/groups", data={"name": "Grup A", "advisor_id": 1})
    page = client.get("/student")
    assert "Grubum: Grup A" in page.text
