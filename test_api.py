import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

import api
import generate_plan

client = TestClient(api.app)

ROOMS = [
    {"name": "salon", "x": 0, "y": 0, "w": 6, "d": 4},
    {"name": "cuisine", "x": 6, "y": 0, "w": 4, "d": 4},
    {"name": "chambre", "x": 0, "y": 4, "w": 6, "d": 4},
]
GOOD = {"rooms": ROOMS, "doors": [{"x": 6, "y": 2, "wall": "vertical"},
                                  {"x": 3, "y": 4, "wall": "horizontal"}]}
DESCRIPTION = "une maison avec un salon, une cuisine et une chambre"


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_create_plan(monkeypatch):
    monkeypatch.setattr(generate_plan, "chat", lambda messages: json.dumps(GOOD))
    response = client.post("/plans", json={"description": DESCRIPTION})
    assert response.status_code == 200
    plan = response.json()["plan"]
    assert len(plan["rooms"]) == 3
    assert len(plan["camera_path"]) >= 2


def test_description_too_short():
    assert client.post("/plans", json={"description": "a"}).status_code == 422


def test_model_never_gives_a_valid_plan(monkeypatch):
    bad = {"rooms": ROOMS, "doors": []}   # aucune porte
    monkeypatch.setattr(generate_plan, "chat", lambda messages: json.dumps(bad))
    response = client.post("/plans", json={"description": DESCRIPTION})
    assert response.status_code == 422
    assert "Aucun plan valide" in response.json()["detail"]


def test_ollama_is_down(monkeypatch):
    def down(messages):
        raise urllib.error.URLError("connection refused")
    monkeypatch.setattr(generate_plan, "chat", down)
    response = client.post("/plans", json={"description": DESCRIPTION})
    assert response.status_code == 503
