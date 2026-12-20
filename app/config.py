"""Uygulama ayarları. Değerler .env dosyasından veya ortam değişkenlerinden okunur."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Örnek: postgresql+psycopg://kullanici:sifre@localhost:5432/sapts
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./sapts_dev.db")

# Oturum çerezini imzalamak için kullanılır. Gerçek değer .env dosyasında durur.
SECRET_KEY: str = os.getenv("SECRET_KEY", "gelistirme-icin-degistirin")

# Teslim edilen dosyaların saklandığı klasör (varsayılan: proje klasöründeki "uploads").
UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", str(Path(__file__).parent.parent / "uploads"))

APP_NAME = "Öğrenci–Danışman Görüşme ve Proje Takip Sistemi"
