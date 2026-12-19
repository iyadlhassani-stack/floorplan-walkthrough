"""Génération de plans en arrière-plan.

generate() ajoute chaque essai à une liste au fur et à mesure : la page peut donc
interroger l'état et afficher les essais du modèle en direct.
"""
import threading
import urllib.error
import uuid
from concurrent.futures import ThreadPoolExecutor

import generate_plan

MAX_KEPT = 50  # on oublie les plus anciennes générations

_executor = ThreadPoolExecutor(max_workers=1)  # Ollama traite une requête à la fois
_lock = threading.Lock()
_plans = {}


def start(description):
    """Met la génération en file d'attente et renvoie son identifiant."""
    plan_id = uuid.uuid4().hex
    entry = {"status": "queued", "attempts": [], "plan": None, "error": None}
    with _lock:
        _plans[plan_id] = entry
        while len(_plans) > MAX_KEPT:
            del _plans[next(iter(_plans))]
    _executor.submit(_run, entry, description)
    return plan_id


def _run(entry, description):
    entry["status"] = "running"
    try:
        plan = generate_plan.generate(description, entry["attempts"])
        if plan is None:
            entry["error"] = (f"Aucun plan valide après {generate_plan.MAX_TRIES} essais. "
                              "Reformule ta description.")
            entry["status"] = "failed"
        else:
            entry["plan"] = plan
            entry["status"] = "done"
    except urllib.error.URLError:
        entry["error"] = "Ollama ne répond pas. Lance l'app Ollama puis réessaie."
        entry["status"] = "failed"
    except Exception as e:
        entry["error"] = f"erreur inattendue : {e}"
        entry["status"] = "failed"


def read(plan_id):
    """État d'une génération, ou None si l'identifiant est inconnu."""
    with _lock:
        entry = _plans.get(plan_id)
    if entry is None:
        return None
    return {
        "status": entry["status"],
        "attempts": list(entry["attempts"]),
        "plan": entry["plan"],
        "error": entry["error"],
        "max_tries": generate_plan.MAX_TRIES,
    }
