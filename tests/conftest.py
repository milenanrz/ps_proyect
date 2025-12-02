import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
from db_connection import get_session

from unittest.mock import AsyncMock
import routers.web as router

from models import PhotographerSQL

# ----------------------------------------------------
# 1. ENGINE DE PRUEBAS (en memoria)
# ----------------------------------------------------
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine_test = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    future=True
)

# ----------------------------------------------------
# 2. Crear tablas antes de los tests
# ----------------------------------------------------
@pytest.fixture(scope="session", autouse=True)
def initialize_database():
    import asyncio

    async def create_tables():
        async with engine_test.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)

    asyncio.run(create_tables())
    yield


# ----------------------------------------------------
# 3. Override del get_session para usar el engine de test
# ----------------------------------------------------
async def override_get_session():
    async_session = async_sessionmaker(engine_test, expire_on_commit=False)
    async with async_session() as session:
        yield session

app.dependency_overrides[get_session] = override_get_session

@pytest.fixture(autouse=True)
def mock_supabase_upload(monkeypatch):
    monkeypatch.setattr(
        router,
        "upload_img_supabase",
        AsyncMock(return_value="fake_image_url.jpg")
    )


@pytest.fixture
async def sample_photographer(override_get_session):
    async for session in override_get_session():
        photographer = PhotographerSQL(
            name="Original Name",
            genre="Masculino",
            nationality="Colombia",
            photographic_style_name="Retrato",
            is_alive=True,
            photographer_image_path="initial.jpg"
        )
        session.add(photographer)
        await session.commit()
        await session.refresh(photographer)
        return photographer
# ----------------------------------------------------
# 4. TestClient
# ----------------------------------------------------
@pytest.fixture
def client():
    return TestClient(app)
