"""Génère un plan.json à partir d'une description en texte, avec Ollama.

Boucle : le modèle propose les pièces et les portes -> le code calcule le trajet de caméra
-> validate_plan vérifie le tout -> si erreurs, on les renvoie au modèle (maximum MAX_TRIES essais).
"""
import json
import os
import re
import sys
import urllib.request

from camera_path import auto_path
from room_check import missing_rooms
from validate_plan import validate

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/chat")
MODEL = os.environ.get("PLAN_MODEL", "qwen2.5:3b")
MAX_TRIES = int(os.environ.get("PLAN_MAX_TRIES", "4"))

# Schéma : le modèle ne peut produire que ces champs et ces types
SCHEMA = {
    "type": "object",
    "properties": {
        "rooms": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "x": {"type": "number"},
                    "y": {"type": "number"},
                    "w": {"type": "number"},
                    "d": {"type": "number"},
                },
                "required": ["name", "x", "y", "w", "d"],
            },
        },
        "doors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "x": {"type": "number"},
                    "y": {"type": "number"},
                    "wall": {"type": "string", "enum": ["vertical", "horizontal"]},
                },
                "required": ["x", "y", "wall"],
            },
        },
    },
    "required": ["rooms", "doors"],
}

SYSTEM = """You design simple house floor plans as JSON.
Rules:
- Every room is a rectangle: x, y = bottom-left corner, w = width (along x), d = depth (along y), in meters.
- Rooms must touch each other along a wall but NEVER overlap.
- Every room must be connected to the rest of the house by at least one door.
- A door sits exactly on the wall shared by two rooms, at least 0.5 m away from the wall's ends.
  wall = "vertical" for a wall at constant x, "horizontal" for a wall at constant y.
- Do not describe a camera path: it is computed automatically.

Example of a valid answer:
{"rooms": [{"name": "living", "x": 0, "y": 0, "w": 6, "d": 4},
           {"name": "kitchen", "x": 6, "y": 0, "w": 4, "d": 4}],
 "doors": [{"x": 6, "y": 2, "wall": "vertical"}]}
"""


def chat(messages, temperature=0.2):
    """Envoie la conversation à Ollama et renvoie le texte de la réponse."""
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "format": SCHEMA,
        "stream": False,
        "options": {"temperature": temperature},
    }).encode()
    req = urllib.request.Request(
        OLLAMA_URL, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=300) as response:
        return json.load(response)["message"]["content"]


def without_camera_advice(error):
    """Le trajet est calculé par le code : on retire les consignes sur camera_path."""
    return re.split(r"(?: et|;) fais passer camera_path.*", error)[0]


def check(raw, description):
    """Renvoie (plan, erreurs) pour une réponse brute du modèle."""
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, [f"JSON illisible : {e}"]
    plan = {"wall_height": 2.7, "wall_thickness": 0.15, **plan}
    if isinstance(plan.get("rooms"), list):
        for room in plan["rooms"]:
            if isinstance(room, dict) and isinstance(room.get("name"), str):
                room["name"] = room["name"].replace("_", " ")
    try:
        plan["camera_path"] = auto_path(plan)
        errors = validate(plan) + missing_rooms(description, plan)
        return plan, [without_camera_advice(e) for e in errors]
    except Exception as e:  # valeurs de mauvais type, etc.
        return plan, [f"plan inexploitable : {e}"]


def temperature_for(attempt):
    """0,2 au premier essai, puis +0,15 à chaque échec (plafonné à 0,9) pour faire explorer le modèle."""
    return round(min(0.2 + 0.15 * (attempt - 1), 0.9), 2)


def generate(description, trace=None):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": description},
    ]
    for attempt in range(1, MAX_TRIES + 1):
        raw = chat(messages, temperature=temperature_for(attempt))
        plan, errors = check(raw, description)
        print(f"Essai {attempt}/{MAX_TRIES} :", "OK" if not errors else f"{len(errors)} erreur(s)")
        if trace is not None:
            trace.append({"attempt": attempt, "errors": errors, "plan": plan})
        if not errors:
            return plan
        for e in errors:
            print("  -", e)
        # On renvoie au modèle sa réponse et la liste des erreurs
        messages.append({"role": "assistant", "content": raw})
        reminder = ""
        if plan and "doors" in plan:
            # Sans ce rappel, le modèle remplace ses portes au lieu d'en ajouter
            reminder = ("\nYour current doors are: " + json.dumps(plan["doors"])
                        + "\nKeep ALL of these doors, and add the missing ones.")
        messages.append({
            "role": "user",
            "content": "The plan is invalid:\n- " + "\n- ".join(errors)
                       + reminder
                       + "\nFix these problems and return the complete JSON again.",
        })
    return None


if __name__ == "__main__":
    description = " ".join(sys.argv[1:])
    if not description:
        print('Usage : python3 generate_plan.py "une maison avec salon, cuisine et chambre"')
        sys.exit(1)
    plan = generate(description)
    if plan is None:
        print("Échec : aucun plan valide après", MAX_TRIES, "essais")
        sys.exit(1)
    with open("plan_generated.json", "w") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    print("Plan écrit dans plan_generated.json")
