# Öğrenci–Danışman Görüşme ve Proje Takip Sistemi

SE 342 Software Validation and Testing dersi projesi. Öğrenci proje grupları ile danışman
öğretim üyeleri arasındaki görüşmeleri, görevleri, dosya teslimlerini ve geri bildirimleri
tek bir ortamda yönetir.

## Özellikler

| Özellik | Kim yapar | Gereksinim |
|---|---|---|
| Kayıt, giriş, çıkış | Öğrenci, danışman | FR-01, NFR-01 |
| Grup oluşturma ve gruba katılma (en fazla 2 öğrenci) | Öğrenci | FR-02 |
| Uygun görüşme saati ekleme | Danışman | FR-03 |
| Görüşme talebi gönderme | Öğrenci | FR-03 |
| Görüşme talebini onaylama ya da reddetme | Danışman | FR-03 |
| Gruba görev atama, durum takibi | Danışman | FR-04 |
| Göreve dosya teslim etme (sürümlü) | Öğrenci | FR-05 |
| Teslimi onaylama ya da düzeltme isteme | Danışman | FR-06 |
| Rol ve grup bazlı erişim kontrolü | Sistem | FR-07 |
| Grup, üye, danışman ve proje bilgilerini görme | Öğrenci, danışman | FR-08 |

## Teknolojiler

- Python 3.12+ ve FastAPI
- SQLAlchemy 2.0 (ORM)
- PostgreSQL (yerel deneme için SQLite da desteklenir)
- Jinja2 (HTML sayfaları)
- pytest

## Klasör yapısı

```
app/
  config.py            Ayarlar (.env üzerinden DATABASE_URL, SECRET_KEY, UPLOAD_DIR)
  database.py          Veritabanı bağlantısı ve oturum yönetimi
  init_db.py           Tabloları oluşturan betik
  seed.py              Gösterim için örnek hesapları oluşturan betik
  main.py              FastAPI uygulaması
  models/              Veritabanı modelleri
  security.py          Şifre hash'leme ve doğrulama
  timeutil.py          Tarih ve saat yardımcıları
  services.py          İş kuralları: kayıt, giriş, grup
  meeting_services.py  İş kuralları: görüşme saatleri ve talepleri
  task_services.py     İş kuralları: görev, dosya teslimi, geri bildirim, proje bilgisi
  deps.py              Sayfaların ortak yardımcıları (oturumdaki kullanıcı, yetki, şablonlar)
  routers/             Sayfalar: auth.py, groups.py, meetings.py, tasks.py
  templates/           HTML şablonları
tests/                 Otomatik testler
```

Kod üç katmandır: **routers** formu alır ve sayfayı gösterir, **services** iş kuralını uygular,
**models** veriyi tutar. Kuralların hepsi `*_services.py` dosyalarındadır ve arayüz olmadan
test edilir.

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
python -m app.seed
uvicorn app.main:app --reload
```

- `init_db` tabloları oluşturur.
- `seed` gösterim için bir danışman, iki öğrenci ve bir grup ekler (isteğe bağlı).
  Hesapların e-postaları ve ortak şifresi `app/seed.py` dosyasındadır.

Tarayıcıda `http://127.0.0.1:8000` adresini açın.

| Sayfa | Açıklama |
|---|---|
| `/register`, `/login` | Kayıt ve giriş; giriş sonrası role uygun sayfaya yönlendirir |
| `/student` | Grubum: grup oluşturma, gruba katılma, proje bilgisi |
| `/student/meetings` | Danışmanın uygun saatleri ve görüşme taleplerim |
| `/student/tasks` | Grubuma atanan görevler |
| `/advisor` | Sorumlu olduğum gruplar ve projeleri |
| `/advisor/meetings` | Uygun saat ekleme, talepleri onaylama ya da reddetme |
| `/advisor/tasks` | Görev atama ve atadığım görevler |
| `/tasks/{id}` | Görev ayrıntısı: teslimler, sürümler, geri bildirimler |
| `/health/db` | Veritabanı bağlantısını ve tabloları doğrular |

## İş kuralları

- Şifreler hash'lenerek saklanır (NFR-01).
- Bir grupta en fazla 2 öğrenci bulunur; bir öğrenci yalnızca bir gruba üye olabilir (BR-01).
- Öğrenci yalnızca kendi grubunun görev ve dosyalarına erişir (BR-02).
- Danışman yalnızca sorumlu olduğu grupları yönetir (BR-03).
- Her teslim yeni bir sürümdür; önceki teslimler ve geri bildirimler silinmez (BR-04).
- Danışmanın görüşme saatleri birbiriyle çakışamaz; uç uca saatler eklenebilir (FR-03).

## Açık soruların kararları

Gereksinim dokümanındaki açık sorular geliştirme sırasında şöyle karara bağlandı:

| Soru | Karar |
|---|---|
| Q-01 Danışmanı kim seçer? | Grubu oluşturan öğrenci, kayıtlı danışmanlar arasından seçer. |
| Q-02 Görüşme onaya tabi mi? | Evet. Talep "onay bekliyor" olarak açılır; danışman onaylar ya da reddeder. |
| Q-03 Dosya türü ve boyutu? | pdf, docx, zip, txt, png, jpg; en fazla 10 MB. |
| Q-04 Süre dolunca teslim? | İzin verilir, teslim "Geç teslim" olarak işaretlenir. |
| Q-05 İptalde bilgilendirme? | Bildirim gönderilmez; öğrenci talebin durumunu ve danışman notunu sayfasında görür. Reddedilen talebin saati yeniden açılır. |
| Q-06 Puanlama var mı? | Yok. Danışman teslimi onaylar ya da açıklama yazarak düzeltme ister. |

## Testler

```bash
pytest
```

50 otomatik test vardır. Testler bellek içi SQLite ve geçici bir klasör kullanır;
PostgreSQL'deki veriye ve gerçek dosyalara dokunmaz.

| Dosya | Kapsam |
|---|---|
| `tests/test_models.py` | Tablolar ve veritabanı kısıtları |
| `tests/test_auth_groups.py` | Kayıt, giriş, şifre, grup kuralları, rol sayfaları |
| `tests/test_meetings_tasks.py` | Görüşme, görev, dosya teslimi, geri bildirim, yetki, baştan sona akış |

## Proje yönetimi

Gereksinimler, sprintler ve görevler JIRA üzerinde (SAPTS projesi) takip edilir.
Commit mesajları ilgili JIRA görevinin anahtarıyla başlar.

## LLM kullanımı

Bu projede yapay zekâ aracı olarak Claude (Anthropic, Claude Code) kullanılmıştır.

**Kullanım amaçları**

- Proje iskeletinin, veritabanı bağlantısının, modellerin, iş kurallarının, sayfaların ve
  otomatik testlerin yazılması
- Veritabanı tasarımının (9 tablo, 6 enum) SQLAlchemy modellerine dönüştürülmesi
- Use case, sistem bağlam ve gereksinim izlenebilirlik diyagramlarının yeniden çizilmesi
- JIRA'daki sprint ve görev kayıtlarının düzenlenmesi
- PostgreSQL kurulumu ve GitHub entegrasyonu sırasında hata ayıklama

**Önemli düzeltmeler**

- Veritabanı tasarımında enum adları tablolarda farklı yazılmıştı (`time_status` / `slot_status`,
  `consultant_meeting_status` / `meeting_status`); kodda tek bir adlandırma kullanıldı.
- PostgreSQL kurulumu Türkçe yerel ayar nedeniyle başarısız oldu; veritabanı kümesi
  `--locale=C` ile elle oluşturuldu.
- Gereksinim gözden geçirmesinde bulunan eksikler (kayıt, gruba katılma, danışmanın saat
  tanımlaması, dosya türü sınırı) kodda karşılandı ve açık sorular karara bağlandı.
- Üretilen kod okunup çalıştırılarak doğrulandı: tablolar PostgreSQL üzerinde oluşturuldu,
  otomatik testler (`pytest`) geçti ve akış tarayıcıda baştan sona denendi.
