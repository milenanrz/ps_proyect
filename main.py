import os
from urllib.request import Request

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager

from starlette.responses import RedirectResponse

from db_connection import init_db
from routers import web as photography
from security import serializer


@asynccontextmanager
async def lifespan(app:FastAPI):
    await init_db()
    yield

app = FastAPI(
    title="Proyecto de milenanrz",
    description="Hablando de fotografía",
    version="2.0",
    lifespan=lifespan)

app.mount("/images", StaticFiles(directory="images"), name="images")

templates = Jinja2Templates(directory="templates")

app.include_router(photography.router, tags=["WEB"], prefix="/web")
@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse(url="/web/")

@app.middleware("http")
async def add_user_to_templates(request: Request, call_next):
    session = request.cookies.get("session")
    if session:  # 👈 Asegura que no sea None
        try:
            user_data = serializer.loads(session)
            request.state.user = user_data
        except Exception:
            request.state.user = None  # Si la cookie está corrupta
    else:
        request.state.user = None

    response = await call_next(request)
    return response

@app.get("/web/politica-datos")
async def politica_datos():
    # Directorio del archivo main.py
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Ruta del PDF en la raíz del proyecto
    pdf_path = os.path.join(BASE_DIR, "politica_datos.pdf")

    # Verificación por si el archivo no existe
    if not os.path.exists(pdf_path):
        return {"error": f"No se encontró el archivo en: {pdf_path}"}

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename="politica_datos.pdf"
    )