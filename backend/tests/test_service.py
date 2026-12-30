import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_health_without_ui(tmp_path):
    app = create_app(tmp_path)
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as client:
        assert (await client.get("/api/v1/health")).json() == {
            "status": "ok",
            "mode": "local",
            "version": app.version,
        }
        assert (await client.get("/")).status_code == 404
        assert set((await client.get("/openapi.json")).json()["paths"]) == {
            "/api/v1/health"
        }


@pytest.mark.anyio
async def test_only_built_files_are_served(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/main.js").write_text("42")
    (tmp_path / "index.html").write_text("local")
    app = create_app(tmp_path)
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as client:
        assert (await client.get("/")).text == "local"
        assert (await client.get("/assets/main.js")).text == "42"
        for path in ("/api/v1/missing", "/.env", "/src/main.ts"):
            assert (await client.get(path)).status_code == 404
