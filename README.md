# Öğrenci–Danışman Görüşme ve Proje Takip Sistemi

SE 342 Software Validation and Testing dersi projesi. Öğrenci proje grupları ile danışman
öğretim üyeleri arasındaki görüşmeleri, görevleri, dosya teslimlerini ve geri bildirimleri
tek bir ortamda yönetir.

## Teknolojiler

- Python 3.12+ ve FastAPI
- SQLAlchemy 2.0 (ORM)
- PostgreSQL (yerel deneme için SQLite da desteklenir)
- Jinja2 (HTML sayfaları)
- pytest

## Klasör yapısı

```
app/
  config.py      Ayarlar (.env üzerinden DATABASE_URL)
  database.py    Veritabanı bağlantısı ve oturum yönetimi
  init_db.py     Tabloları oluşturan betik
  main.py        FastAPI uygulaması
  models/        Veritabanı modelleri
  security.py    Şifre hash'leme ve doğrulama
  services.py    İş kuralları (kayıt, giriş, grup işlemleri)
  deps.py        Sayfaların ortak yardımcıları (oturumdaki kullanıcı, şablonlar)
  routers/       Sayfalar: auth.py (kayıt, giriş), groups.py (grup, rol sayfaları)
  templates/     HTML şablonları
tests/           Model, kayıt/giriş ve grup testleri
```

## Modeller

| Model | Tablo | İlgili gereksinim |
|---|---|---|
| User | users | FR-01, FR-07 |
| ProjectGroup | project_groups | FR-02, FR-08 |
| GroupMember | group_members | FR-02 |
| Project | projects | FR-08 |
| ConsultantMeetingTime | consultant_meeting_times | FR-03 |
| ConsultantMeeting | consultant_meetings | FR-03 |
| Task | tasks | FR-04 |
| Submission | submissions | FR-05 |
| Feedback | feedback | FR-06 |

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

`.env` dosyasındaki `DATABASE_URL` değerini kendi veritabanınıza göre düzenleyin ve
`SECRET_KEY` için rastgele uzun bir değer yazın.

## Çalıştırma

```bash
python -m app.init_db
uvicorn app.main:app --reload
```

Tarayıcıda `http://127.0.0.1:8000` adresini açın.

| Sayfa | Açıklama | Gereksinim |
|---|---|---|
| `/register` | Öğrenci ya da danışman olarak kayıt | FR-01 |
| `/login` | Giriş; role uygun sayfaya yönlendirir | FR-01 |
| `/student` | Öğrenci sayfası: grup oluşturma, gruba katılma, grup bilgileri | FR-02, FR-08 |
| `/advisor` | Danışman sayfası: sorumlu olunan gruplar | FR-07 |
| `/health/db` | Veritabanı bağlantısını ve tabloları doğrular | |

Kurallar: şifreler hash'lenerek saklanır (NFR-01), bir grupta en fazla 2 öğrenci bulunur,
bir öğrenci yalnızca bir gruba üye olabilir, her rol yalnızca kendi sayfasına erişir.

## Testler

```bash
pytest
```

## Proje yönetimi

Gereksinimler, sprintler ve görevler JIRA üzerinde (SAPTS projesi) takip edilir.

## LLM kullanımı

Bu projede yapay zekâ aracı olarak Claude (Anthropic, Claude Code) kullanılmıştır.

**Kullanım amaçları**

- Proje iskeletinin, veritabanı bağlantısının, modellerin ve model testlerinin yazılması
- Veritabanı tasarımının (9 tablo, 6 enum) SQLAlchemy modellerine dönüştürülmesi
- Use case, sistem bağlam ve gereksinim izlenebilirlik diyagramlarının yeniden çizilmesi
- JIRA'daki sprint ve görev kayıtlarının eksiklerinin tamamlanması
- PostgreSQL kurulumu ve GitHub entegrasyonu sırasında hata ayıklama

**Önemli düzeltmeler**

- Veritabanı tasarımında enum adları tablolarda farklı yazılmıştı (`time_status` / `slot_status`,
  `consultant_meeting_status` / `meeting_status`); kodda tek bir adlandırma kullanıldı.
- PostgreSQL kurulumu Türkçe yerel ayar nedeniyle başarısız oldu; veritabanı kümesi
  `--locale=C` ile elle oluşturuldu.
- Üretilen kod ekip tarafından okunup çalıştırılarak doğrulandı: tablolar PostgreSQL üzerinde
  oluşturuldu ve testler (`pytest`) başarıyla geçti.
