from fastapi.testclient import TestClient

from roomslot.api import create_app


def test_dashboard_and_assets_are_served(tmp_path):
    with TestClient(create_app(tmp_path / "dashboard.sqlite3")) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "Расписание ресурсов" in response.text
        assert client.get("/assets/site.js").status_code == 200
        assert client.get("/assets/site.css").status_code == 200
