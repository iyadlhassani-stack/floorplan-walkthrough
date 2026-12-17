"""Gestion des rendus vidéo : un dossier par rendu, exécutés un par un en arrière-plan."""
import json
import os
import re
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS_DIR = ROOT / "jobs"
RUN_COMMAND = [str(ROOT / "run.sh")]      # appelé avec le dossier du rendu en argument
TIMEOUT_SECONDS = 30 * 60

_ID = re.compile(r"^[0-9a-f]{32}$")
_executor = ThreadPoolExecutor(max_workers=1)   # un seul rendu à la fois (RAM limitée)


def job_dir(job_id):
    """Dossier d'un rendu, ou None si l'identifiant n'a pas la bonne forme."""
    return JOBS_DIR / job_id if _ID.match(job_id) else None


def _write_status(directory, status, error=None):
    tmp = directory / "status.json.tmp"
    tmp.write_text(json.dumps({"status": status, "error": error}))
    os.replace(tmp, directory / "status.json")      # écriture atomique


def read_status(job_id):
    """{'id', 'status', 'error'} ou None si le rendu n'existe pas."""
    directory = job_dir(job_id)
    if directory is None or not (directory / "status.json").exists():
        return None
    return {"id": job_id, **json.loads((directory / "status.json").read_text())}


def video_path(job_id):
    """Chemin de la vidéo si le rendu est terminé, sinon None."""
    status = read_status(job_id)
    if status and status["status"] == "done":
        return job_dir(job_id) / "walkthrough.mp4"
    return None


def create_job(plan):
    """Crée le dossier du rendu, met le rendu en file d'attente et renvoie son identifiant."""
    job_id = uuid.uuid4().hex
    directory = JOBS_DIR / job_id
    directory.mkdir(parents=True)
    (directory / "plan.json").write_text(json.dumps(plan, indent=2))
    _write_status(directory, "queued")
    _executor.submit(_run, job_id)
    return job_id


def _run(job_id):
    directory = JOBS_DIR / job_id
    try:
        _write_status(directory, "running")
        with open(directory / "log.txt", "w") as log:
            result = subprocess.run(
                RUN_COMMAND + [str(directory)],
                stdout=log, stderr=subprocess.STDOUT, timeout=TIMEOUT_SECONDS,
            )
        if result.returncode == 0 and (directory / "walkthrough.mp4").exists():
            _write_status(directory, "done")
        else:
            tail = "\n".join((directory / "log.txt").read_text().splitlines()[-15:])
            _write_status(directory, "failed", tail or "le rendu a échoué sans message")
    except subprocess.TimeoutExpired:
        _write_status(directory, "failed", "rendu trop long (plus de 30 minutes)")
    except Exception as e:      # le fil d'exécution ne doit jamais s'arrêter en silence
        _write_status(directory, "failed", str(e))


def recover():
    """Au démarrage : un rendu resté 'en cours' a été interrompu par l'arrêt du serveur."""
    if not JOBS_DIR.exists():
        return
    for directory in JOBS_DIR.iterdir():
        status = read_status(directory.name)
        if status and status["status"] in ("queued", "running"):
            _write_status(directory, "failed", "interrompu : le serveur a redémarré")
