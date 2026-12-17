from fastapi.testclient import TestClient

import api

client = TestClient(api.app)


def test_home_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "floorplan-walkthrough" in response.text


def test_static_files_are_served():
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200


def test_api_routes_are_not_hidden_by_the_web_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/jobs/" + "0" * 32).status_code == 404
