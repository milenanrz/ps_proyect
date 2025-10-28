from urllib.request import Request

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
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