from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.config import APP_NAME, SECRET_KEY
from app.database import engine, get_db
from app.routers import auth, groups, meetings, tasks

app = FastAPI(title=APP_NAME, version="1.0.0")

# Giriş yapan kullanıcının kimliği imzalı bir çerezde tutulur.
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(meetings.router)
app.include_router(tasks.router)


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict[str, object]:
    """Veritabanı bağlantısını ve tabloların varlığını doğrular."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # bağlantı hatası istemciye 503 olarak döner
        raise HTTPException(status_code=503, detail=f"Veritabanına ulaşılamıyor: {exc}") from exc
    return {
        "veritabani": engine.dialect.name,
        "baglanti": "tamam",
        "tablolar": sorted(inspect(engine).get_table_names()),
    }
