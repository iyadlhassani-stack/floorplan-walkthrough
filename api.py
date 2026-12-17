"""API du projet : décrire une maison en texte -> obtenir un plan."""
import urllib.error

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import generate_plan

app = FastAPI(title="floorplan-walkthrough")


class PlanRequest(BaseModel):
    description: str = Field(min_length=3, max_length=500)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/plans")
def create_plan(request: PlanRequest):
    """Génère un plan à partir d'une description (peut prendre 10 à 60 secondes)."""
    try:
        plan = generate_plan.generate(request.description)
    except urllib.error.URLError:
        raise HTTPException(status_code=503, detail="Ollama ne répond pas. Lance l'app Ollama puis réessaie.")
    if plan is None:
        raise HTTPException(
            status_code=422,
            detail=f"Aucun plan valide après {generate_plan.MAX_TRIES} essais. Reformule ta description.",
        )
    return {"plan": plan}
