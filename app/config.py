"""Uygulama ayarları. Değerler .env dosyasından veya ortam değişkenlerinden okunur."""

import os

from dotenv import load_dotenv

load_dotenv()

# Örnek: postgresql+psycopg://kullanici:sifre@localhost:5432/sapts
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./sapts_dev.db")

# Oturum çerezini imzalamak için kullanılır. Gerçek değer .env dosyasında durur.
SECRET_KEY: str = os.getenv("SECRET_KEY", "gelistirme-icin-degistirin")

APP_NAME ="Öğrenci–Danışman Görüşme ve Proje Takip Sistemi"
