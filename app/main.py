from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.config import APP_NAME, SECRET_KEY
from app.database import engine, get_db
from app.deps import templates
from app.routers import auth, groups, meetings, tasks

app = FastAPI(title=APP_NAME, version="1.0.0")

# Giriş yapan kullanıcının kimliği imzalı bir çerezde tutulur.
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(meetings.router)
app.include_router(tasks.router)

ERROR_TITLES = {403: "Erişim yetkiniz yok", 404: "Sayfa bulunamadı"}


@app.exception_handler(StarletteHTTPException)
async def error_page(request: Request, exc: StarletteHTTPException):
    """403 ve 404 hatalarında ham JSON yerine uygulamanın hata sayfasını gösterir."""
    if exc.status_code not in ERROR_TITLES:
        return await http_exception_handler(request, exc)
    message = exc.detail
    if message == "Not Found":  # adres hiçbir sayfayla eşleşmediğinde gelen varsayılan metin
        message = "Aradığınız sayfa yok ya da adresi yanlış yazılmış."
    context = {"title": ERROR_TITLES[exc.status_code], "message": message}
    return templates.TemplateResponse(request, "error.html", context, status_code=exc.status_code)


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
