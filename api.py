"""API du projet : décrire une maison en texte -> plan -> rendu vidéo."""
import urllib.error
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import generate_plan
import jobs
from camera_path import auto_path
from validate_plan import validate

MAX_ROOMS = 12
MAX_DOORS = 30


@asynccontextmanager
async def lifespan(app):
    jobs.recover()
    yield


app = FastAPI(title="floorplan-walkthrough", lifespan=lifespan)


class PlanRequest(BaseModel):
    description: str = Field(min_length=3, max_length=500)


class JobRequest(BaseModel):
    plan: dict


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/plans")
def create_plan(request: PlanRequest):
    """Génère un plan à partir d'une description (peut prendre 10 à 60 secondes)."""
    try:
        attempts = []
        plan = generate_plan.generate(request.description, attempts)
    except urllib.error.URLError:
        raise HTTPException(status_code=503, detail="Ollama ne répond pas. Lance l'app Ollama puis réessaie.")
    if plan is None:
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=422, content={
            "detail": f"Aucun plan valide après {generate_plan.MAX_TRIES} essais. Reformule ta description.",
            "attempts": attempts,
        })
    return {"plan": plan, "attempts": attempts}


@app.post("/jobs", status_code=202)
def create_job(request: JobRequest):
    """Lance le rendu vidéo d'un plan. Répond tout de suite avec un identifiant."""
    plan = dict(request.plan)
    plan.setdefault("wall_height", 2.7)
    plan.setdefault("wall_thickness", 0.15)
    try:
        if len(plan.get("rooms", [])) > MAX_ROOMS or len(plan.get("doors", [])) > MAX_DOORS:
            raise HTTPException(status_code=422, detail=["plan trop grand"])
        if "camera_path" not in plan:
            plan["camera_path"] = auto_path(plan)
        errors = validate(plan)
    except HTTPException:
        raise
    except Exception as e:
        errors = [f"plan inexploitable : {e}"]
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return {"id": jobs.create_job(plan), "status": "queued"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    status = jobs.read_status(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail="rendu introuvable")
    return status


@app.get("/jobs/{job_id}/video")
def get_video(job_id: str):
    status = jobs.read_status(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail="rendu introuvable")
    path = jobs.video_path(job_id)
    if path is None:
        raise HTTPException(status_code=409, detail=f"la vidéo n'est pas prête (état : {status['status']})")
    return FileResponse(path, media_type="video/mp4", filename="walkthrough.mp4")


# Page web : à déclarer en dernier, sinon elle masquerait les routes de l'API
from pathlib import Path  # noqa: E402

from fastapi.staticfiles import StaticFiles  # noqa: E402

app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
