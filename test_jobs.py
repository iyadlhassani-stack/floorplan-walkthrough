import time

import pytest
from fastapi.testclient import TestClient

import api
import jobs

client = TestClient(api.app)

PLAN = {
    "rooms": [
        {"name": "salon", "x": 0, "y": 0, "w": 6, "d": 4},
        {"name": "cuisine", "x": 6, "y": 0, "w": 4, "d": 4},
    ],
    "doors": [{"x": 6, "y": 2, "wall": "vertical"}],
}


def fake_run(tmp_path, body):
    """Faux run.sh : un petit script qui remplace le vrai rendu."""
    script = tmp_path / "fake_run.sh"
    script.write_text("#!/usr/bin/env bash\ncd \"$1\"\n" + body + "\n")
    script.chmod(0o755)
    return [str(script)]


@pytest.fixture(autouse=True)
def isolated_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(jobs, "RUN_COMMAND", fake_run(tmp_path, "echo rendu; touch walkthrough.mp4"))


def wait_for(job_id, wanted, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        status = client.get(f"/jobs/{job_id}").json()
        if status["status"] in wanted:
            return status
        time.sleep(0.05)
    raise AssertionError("rendu trop lent dans le test")


def test_job_lifecycle():
    response = client.post("/jobs", json={"plan": PLAN})
    assert response.status_code == 202
    job_id = response.json()["id"]
    assert wait_for(job_id, {"done"})["status"] == "done"
    video = client.get(f"/jobs/{job_id}/video")
    assert video.status_code == 200 and video.headers["content-type"] == "video/mp4"


def test_job_gets_the_camera_path():
    job_id = client.post("/jobs", json={"plan": PLAN}).json()["id"]
    wait_for(job_id, {"done"})
    saved = (jobs.JOBS_DIR / job_id / "plan.json").read_text()
    assert "camera_path" in saved


def test_invalid_plan_is_rejected_and_creates_nothing():
    bad = {"rooms": [dict(PLAN["rooms"][0]), dict(PLAN["rooms"][0], name="copie")], "doors": []}
    response = client.post("/jobs", json={"plan": bad})
    assert response.status_code == 422
    assert not jobs.JOBS_DIR.exists() or not list(jobs.JOBS_DIR.iterdir())


def test_failed_render_reports_the_error(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "RUN_COMMAND", fake_run(tmp_path, "echo boom; exit 1"))
    job_id = client.post("/jobs", json={"plan": PLAN}).json()["id"]
    status = wait_for(job_id, {"failed"})
    assert "boom" in status["error"]


def test_video_not_ready_returns_409(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "RUN_COMMAND", fake_run(tmp_path, "sleep 1; touch walkthrough.mp4"))
    job_id = client.post("/jobs", json={"plan": PLAN}).json()["id"]
    assert client.get(f"/jobs/{job_id}/video").status_code == 409
    wait_for(job_id, {"done"})


def test_unknown_and_malformed_ids_return_404():
    assert client.get("/jobs/" + "0" * 32).status_code == 404
    assert client.get("/jobs/not-an-id").status_code == 404
    assert client.get("/jobs/not-an-id/video").status_code == 404


def test_interrupted_jobs_are_marked_failed_at_startup():
    directory = jobs.JOBS_DIR / ("a" * 32)
    directory.mkdir(parents=True)
    jobs._write_status(directory, "running")
    jobs.recover()
    status = jobs.read_status("a" * 32)
    assert status["status"] == "failed" and "interrompu" in status["error"]
