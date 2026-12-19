import json
import time
import urllib.error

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


def start(description=DESCRIPTION):
    response = client.post("/plans", json={"description": description})
    assert response.status_code == 202
    return response.json()["id"]


def wait_for_plan(plan_id, timeout=10):
    """Interroge GET /plans/{id} jusqu'à la fin de la génération, comme le fait la page."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        state = client.get(f"/plans/{plan_id}").json()
        if state["status"] in ("done", "failed"):
            return state
        time.sleep(0.05)
    raise AssertionError("la génération ne se termine pas")


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_create_plan(monkeypatch):
    monkeypatch.setattr(generate_plan, "chat", lambda messages, temperature=0.2: json.dumps(GOOD))
    state = wait_for_plan(start())
    assert state["status"] == "done"
    assert len(state["plan"]["rooms"]) == 3
    assert len(state["plan"]["camera_path"]) >= 2
    assert len(state["attempts"]) == 1 and state["attempts"][0]["errors"] == []


def test_description_too_short():
    assert client.post("/plans", json={"description": "a"}).status_code == 422


def test_unknown_plan_is_404():
    assert client.get("/plans/" + "0" * 32).status_code == 404


def test_model_never_gives_a_valid_plan(monkeypatch):
    bad = {"rooms": ROOMS, "doors": []}   # aucune porte
    monkeypatch.setattr(generate_plan, "chat", lambda messages, temperature=0.2: json.dumps(bad))
    state = wait_for_plan(start())
    assert state["status"] == "failed"
    assert "Aucun plan valide" in state["error"]
    assert len(state["attempts"]) == generate_plan.MAX_TRIES
    assert all(a["errors"] for a in state["attempts"])


def test_attempts_show_the_repair(monkeypatch):
    answers = [json.dumps({"rooms": ROOMS, "doors": []}), json.dumps(GOOD)]
    monkeypatch.setattr(generate_plan, "chat", lambda messages, temperature=0.2: answers.pop(0))
    state = wait_for_plan(start())
    assert state["status"] == "done"
    assert len(state["attempts"]) == 2
    assert state["attempts"][0]["errors"] and state["attempts"][1]["errors"] == []


def test_ollama_is_down(monkeypatch):
    def down(messages, temperature=0.2):
        raise urllib.error.URLError("connection refused")
    monkeypatch.setattr(generate_plan, "chat", down)
    state = wait_for_plan(start())
    assert state["status"] == "failed"
    assert "Ollama" in state["error"]


def test_each_attempt_keeps_the_proposed_plan(monkeypatch):
    monkeypatch.setattr(generate_plan, "chat", lambda messages, temperature=0.2: json.dumps(GOOD))
    state = wait_for_plan(start())
    assert len(state["attempts"][0]["plan"]["rooms"]) == 3
