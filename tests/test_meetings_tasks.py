"""Görüşme, görev, dosya teslimi ve geri bildirim testleri.

Bellek içi SQLite ve geçici bir klasör kullanır; PostgreSQL'e ve gerçek dosyalara dokunmaz.
"""

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import config, meeting_services, services, task_services
from app.database import Base, get_db
from app.main import app
from app.models.enums import (
    FeedbackDecision,
    MeetingStatus,
    SlotStatus,
    TaskStatus,
    UserRole,
)
from app.timeutil import as_utc, now_utc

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


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    """Testlerde dosyalar geçici klasöre yazılır."""
    monkeypatch.setattr(config, "UPLOAD_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture()
def client(engine):
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _user(db, email, role):
    return services.register_user(db, email.split("@")[0], email, PASSWORD, role)


@pytest.fixture()
def world(db):
    """Bir danışman, o danışmana bağlı bir grup ve başka bir danışmanın grubu."""
    advisor = _user(db, "hoca@okul.edu.tr", UserRole.advisor)
    other_advisor = _user(db, "diger.hoca@okul.edu.tr", UserRole.advisor)
    student = _user(db, "ali@okul.edu.tr", UserRole.student)
    outsider = _user(db, "veli@okul.edu.tr", UserRole.student)
    group = services.create_group(db, student, "Grup 1", advisor.id)
    other_group = services.create_group(db, outsider, "Grup 2", other_advisor.id)
    return {
        "advisor": advisor,
        "other_advisor": other_advisor,
        "student": student,
        "outsider": outsider,
        "group": group,
        "other_group": other_group,
    }


def _slot(db, advisor, hours=24):
    start = now_utc() + timedelta(hours=hours)
    return meeting_services.add_slot(db, advisor, start, start + timedelta(minutes=30))


def _task(db, world):
    return task_services.create_task(
        db, world["advisor"], world["group"].id, "Rapor", "İlk rapor", now_utc() + timedelta(days=7)
    )


# ---------- Görüşme planlama (FR-03) ----------


def test_ogrenci_uygun_saate_gorusme_talep_eder(db, world):
    slot = _slot(db, world["advisor"])
    assert meeting_services.list_available_slots(db, world["advisor"].id) == [slot]

    meeting = meeting_services.request_meeting(db, world["student"], slot.id, "Proje konusu")

    assert meeting.status == MeetingStatus.pending
    assert meeting.group_id == world["group"].id
    assert slot.status == SlotStatus.unavailable
    assert meeting_services.list_available_slots(db, world["advisor"].id) == []


def test_uygun_olmayan_saate_gorusme_olusturulamaz(db, world):
    slot = _slot(db, world["advisor"])
    meeting_services.request_meeting(db, world["student"], slot.id, "İlk talep")
    with pytest.raises(services.ServiceError):
        meeting_services.request_meeting(db, world["student"], slot.id, "İkinci talep")


def test_baska_danismanin_saatine_talep_edilemez(db, world):
    slot = _slot(db, world["other_advisor"])
    with pytest.raises(services.ServiceError):
        meeting_services.request_meeting(db, world["student"], slot.id, "")


def test_gecmis_saat_eklenemez(db, world):
    past = now_utc() - timedelta(hours=1)
    with pytest.raises(services.ServiceError):
        meeting_services.add_slot(db, world["advisor"], past, past + timedelta(minutes=30))


def test_bitis_baslangictan_once_olamaz(db, world):
    start = now_utc() + timedelta(days=1)
    with pytest.raises(services.ServiceError):
        meeting_services.add_slot(db, world["advisor"], start, start - timedelta(minutes=5))


@pytest.mark.parametrize(
    "start_min, end_min",
    [(15, 45), (-15, 15), (0, 30), (5, 25), (-10, 40)],
    ids=["sonu_tasiyor", "basi_tasiyor", "ayni_saat", "icinde", "kapsiyor"],
)
def test_cakisan_saat_eklenemez(db, world, start_min, end_min):
    """DEF-01: danışmanın var olan 30 dakikalık saatiyle çakışan aralık reddedilir."""
    slot = _slot(db, world["advisor"])
    start = as_utc(slot.starts_at)
    with pytest.raises(services.ServiceError, match="çakışıyor"):
        meeting_services.add_slot(
            db, world["advisor"], start + timedelta(minutes=start_min), start + timedelta(minutes=end_min)
        )


def test_uc_uca_saat_ve_baska_danismanin_saati_cakismaz(db, world):
    slot = _slot(db, world["advisor"])
    start, end = as_utc(slot.starts_at), as_utc(slot.ends_at)
    meeting_services.add_slot(db, world["advisor"], end, end + timedelta(minutes=30))
    meeting_services.add_slot(db, world["advisor"], start - timedelta(minutes=30), start)
    meeting_services.add_slot(db, world["other_advisor"], start, end)
    assert len(meeting_services.list_advisor_slots(db, world["advisor"].id)) == 3


def test_danisman_talebi_onaylar(db, world):
    slot = _slot(db, world["advisor"])
    meeting = meeting_services.request_meeting(db, world["student"], slot.id, "")
    meeting_services.decide_meeting(db, world["advisor"], meeting.id, approve=True, note="Uygun")
    assert meeting.status == MeetingStatus.approved
    assert meeting.decision_note == "Uygun"
    assert slot.status == SlotStatus.unavailable


def test_reddedilen_talebin_saati_yeniden_acilir(db, world):
    slot = _slot(db, world["advisor"])
    meeting = meeting_services.request_meeting(db, world["student"], slot.id, "")
    meeting_services.decide_meeting(db, world["advisor"], meeting.id, approve=False)
    assert meeting.status == MeetingStatus.rejected
    assert slot.status == SlotStatus.available


def test_baska_danisman_talebe_karar_veremez(db, world):
    slot = _slot(db, world["advisor"])
    meeting = meeting_services.request_meeting(db, world["student"], slot.id, "")
    with pytest.raises(services.ServiceError):
        meeting_services.decide_meeting(db, world["other_advisor"], meeting.id, approve=True)


# ---------- Görev yönetimi (FR-04, BR-03) ----------


def test_danisman_gorev_atar_ogrenci_gorur(db, world):
    task = _task(db, world)
    assert task.status == TaskStatus.todo
    assert task_services.list_group_tasks(db, world["group"].id) == [task]
    assert task_services.get_task(db, world["student"], task.id).id == task.id


def test_danisman_sorumlu_olmadigi_gruba_gorev_atayamaz(db, world):
    with pytest.raises(services.ServiceError):
        task_services.create_task(
            db, world["advisor"], world["other_group"].id, "Rapor", "", now_utc() + timedelta(days=1)
        )


def test_gorev_durum_degisikligi_kaydedilir(db, world):
    task = _task(db, world)
    task_services.start_task(db, world["student"], task.id)
    assert task.status == TaskStatus.in_progress


# ---------- Yetkilendirme (FR-07, BR-02) ----------


def test_ogrenci_baska_grubun_gorevine_erisemez(db, world):
    task = _task(db, world)
    with pytest.raises(services.AccessError):
        task_services.get_task(db, world["outsider"], task.id)
    with pytest.raises(services.AccessError):
        task_services.get_task(db, world["other_advisor"], task.id)


# ---------- Dosya teslimi (FR-05, BR-04) ----------


def test_gecerli_dosya_teslim_kaydi_olusturur(db, world):
    task = _task(db, world)
    submission = task_services.submit_file(db, world["student"], task.id, "rapor.pdf", b"icerik")

    assert submission.version_no == 1
    assert submission.task_id == task.id
    assert Path(submission.file_path).read_bytes() == b"icerik"
    assert task.status == TaskStatus.submitted


def test_gecersiz_dosya_turu_ve_bos_dosya_reddedilir(db, world):
    task = _task(db, world)
    with pytest.raises(services.ServiceError):
        task_services.submit_file(db, world["student"], task.id, "virus.exe", b"icerik")
    with pytest.raises(services.ServiceError):
        task_services.submit_file(db, world["student"], task.id, "rapor.pdf", b"")
    assert task.submissions == []


def test_dosya_adindaki_klasor_yolu_temizlenir(db, world, upload_dir):
    task = _task(db, world)
    submission = task_services.submit_file(
        db, world["student"], task.id, "../../gizli/rapor.pdf", b"icerik"
    )
    assert submission.file_name == "rapor.pdf"
    assert Path(submission.file_path).parent == upload_dir / f"task_{task.id}"


def test_onceki_teslimler_ve_geri_bildirimler_korunur(db, world):
    task = _task(db, world)
    first = task_services.submit_file(db, world["student"], task.id, "v1.pdf", b"bir")
    task_services.give_feedback(
        db, world["advisor"], first.id, FeedbackDecision.revision_requested, "Kaynak ekleyin"
    )
    assert task.status == TaskStatus.revision_requested

    second = task_services.submit_file(db, world["student"], task.id, "v2.pdf", b"iki")

    assert [s.version_no for s in task.submissions] == [1, 2]
    assert Path(first.file_path).read_bytes() == b"bir"
    assert Path(second.file_path).read_bytes() == b"iki"
    assert first.feedback[0].comment == "Kaynak ekleyin"


# ---------- Geri bildirim (FR-06) ----------


def test_duzeltme_isterken_aciklama_zorunludur(db, world):
    task = _task(db, world)
    submission = task_services.submit_file(db, world["student"], task.id, "v1.pdf", b"bir")
    with pytest.raises(services.ServiceError):
        task_services.give_feedback(
            db, world["advisor"], submission.id, FeedbackDecision.revision_requested, "  "
        )


def test_onaylanan_goreve_yeni_teslim_yapilamaz(db, world):
    task = _task(db, world)
    submission = task_services.submit_file(db, world["student"], task.id, "v1.pdf", b"bir")
    task_services.give_feedback(db, world["advisor"], submission.id, FeedbackDecision.approved, "")
    assert task.status == TaskStatus.approved
    with pytest.raises(services.ServiceError):
        task_services.submit_file(db, world["student"], task.id, "v2.pdf", b"iki")


def test_ayni_teslim_iki_kez_degerlendirilemez(db, world):
    task = _task(db, world)
    submission = task_services.submit_file(db, world["student"], task.id, "v1.pdf", b"bir")
    task_services.give_feedback(db, world["advisor"], submission.id, FeedbackDecision.approved, "")
    with pytest.raises(services.ServiceError):
        task_services.give_feedback(
            db, world["advisor"], submission.id, FeedbackDecision.approved, ""
        )


def test_baska_danisman_teslimi_degerlendiremez(db, world):
    task = _task(db, world)
    submission = task_services.submit_file(db, world["student"], task.id, "v1.pdf", b"bir")
    with pytest.raises(services.AccessError):
        task_services.give_feedback(
            db, world["other_advisor"], submission.id, FeedbackDecision.approved, ""
        )


# ---------- Proje bilgisi (FR-08) ----------


def test_proje_bilgisi_kaydedilir_ve_guncellenir(db, world):
    task_services.save_project(db, world["student"], "Takip Sistemi", "İlk açıklama")
    task_services.save_project(db, world["student"], "Takip Sistemi v2", "")
    db.refresh(world["group"])
    assert world["group"].project.title == "Takip Sistemi v2"
    assert world["group"].project.description is None


# ---------- Sayfalar: baştan sona akış ----------


def _login(client, email):
    client.post("/logout")
    return client.post("/login", data={"email": email, "password": PASSWORD})


def _local(delta):
    """Formdaki datetime-local alanının beklediği biçimde yerel saat."""
    return (now_utc() + delta).astimezone().strftime("%Y-%m-%dT%H:%M")


def test_sayfalar_uzerinden_tum_akis(client, db, world):
    # Danışman saat açar ve görev atar.
    _login(client, "hoca@okul.edu.tr")
    client.post(
        "/advisor/slots",
        data={"starts_at": _local(timedelta(days=1)), "ends_at": _local(timedelta(days=1, minutes=30))},
    )
    client.post(
        "/advisor/tasks",
        data={
            "group_id": world["group"].id,
            "title": "Ara rapor",
            "description": "PDF olarak yükleyin",
            "due_at": _local(timedelta(days=7)),
        },
    )
    assert "Ara rapor" in client.get("/advisor/tasks").text

    # Öğrenci görüşme talep eder, görevi görür ve dosya teslim eder.
    _login(client, "ali@okul.edu.tr")
    assert "Görüşme talep et" in client.get("/student/meetings").text
    client.post("/meetings", data={"slot_id": 1, "topic": "Rapor hakkında"})
    assert "Onay bekliyor" in client.get("/student/meetings").text
    assert "Ara rapor" in client.get("/student/tasks").text
    client.post("/tasks/1/submissions", files={"file": ("rapor.pdf", b"icerik", "application/pdf")})
    page = client.get("/tasks/1").text
    assert "Sürüm 1" in page and "rapor.pdf" in page
    assert client.get("/submissions/1/download").content == b"icerik"

    # Danışman talebi onaylar ve teslim için düzeltme ister.
    _login(client, "hoca@okul.edu.tr")
    client.post("/meetings/1/decision", data={"decision": "approve", "note": "Görüşelim"})
    client.post(
        "/submissions/1/feedback",
        data={"decision": "revision_requested", "comment": "Kaynakça eksik"},
    )

    # Öğrenci kararı ve geri bildirimi görür.
    _login(client, "ali@okul.edu.tr")
    assert "Onaylandı" in client.get("/student/meetings").text
    page = client.get("/tasks/1").text
    assert "Düzeltme istendi" in page and "Kaynakça eksik" in page


def test_yetkisiz_kullanici_gorev_ve_dosyaya_erisemez(client, db, world):
    task = _task(db, world)
    task_services.submit_file(db, world["student"], task.id, "rapor.pdf", b"icerik")

    _login(client, "veli@okul.edu.tr")
    assert client.get(f"/tasks/{task.id}").status_code == 403
    assert client.get("/submissions/1/download").status_code == 403
    assert client.get("/advisor/tasks").status_code == 403

    client.post("/logout")
    response = client.get(f"/tasks/{task.id}", follow_redirects=False)
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_hatali_islemde_sayfada_hata_mesaji_gosterilir(client, db, world):
    task = _task(db, world)
    _login(client, "ali@okul.edu.tr")
    response = client.post(
        f"/tasks/{task.id}/submissions",
        files={"file": ("zararli.exe", b"icerik", "application/octet-stream")},
    )
    assert "Bu dosya türü kabul edilmiyor" in response.text
