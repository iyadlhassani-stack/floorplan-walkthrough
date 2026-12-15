"""Vérifie qu'un plan.json est cohérent avant de lancer Blender."""
import json
import math
import sys

DOOR_W = 1.0
EPS = 1e-6


def room_at(rooms, x, y):
    """Nom de la pièce qui contient le point (x, y), sinon None."""
    for r in rooms:
        if r["x"] <= x < r["x"] + r["w"] and r["y"] <= y < r["y"] + r["d"]:
            return r["name"]
    return None


def shared_wall(a, b):
    """Porte conseillée au milieu du mur commun de deux pièces, ou None."""
    for left, right in ((a, b), (b, a)):
        if abs(left["x"] + left["w"] - right["x"]) < EPS:
            lo = max(left["y"], right["y"])
            hi = min(left["y"] + left["d"], right["y"] + right["d"])
            if hi - lo >= DOOR_W:
                return {"x": right["x"], "y": round((lo + hi) / 2, 2), "wall": "vertical"}
    for low, high in ((a, b), (b, a)):
        if abs(low["y"] + low["d"] - high["y"]) < EPS:
            lo = max(low["x"], high["x"])
            hi = min(low["x"] + low["w"], high["x"] + high["w"])
            if hi - lo >= DOOR_W:
                return {"x": round((lo + hi) / 2, 2), "y": high["y"], "wall": "horizontal"}
    return None


def door_hint(a, b, doors):
    """Phrase qui dit quoi faire pour relier les pièces a et b."""
    wall = shared_wall(a, b)
    if wall is None:
        return (f"{a['name']} et {b['name']} n'ont pas de mur commun d'au moins {DOOR_W} m : "
                f"déplace une des deux pièces pour qu'elles se touchent")
    same_line = [d for d in doors if d["wall"] == wall["wall"] and (
        abs(d["x"] - wall["x"]) < EPS if wall["wall"] == "vertical" else abs(d["y"] - wall["y"]) < EPS)]
    if same_line:
        point = [same_line[0]["x"], same_line[0]["y"]]
        return f"la porte existe déjà ; fais passer camera_path par le point {point}"
    point = [wall["x"], wall["y"]]
    return (f"ajoute la porte {json.dumps(wall)} (mur commun de {a['name']} et {b['name']}) "
            f"et fais passer camera_path par le point {point}")


def validate(plan):
    errors = []

    # 1. Champs obligatoires
    for key in ("wall_height", "wall_thickness", "rooms", "doors", "camera_path"):
        if key not in plan:
            errors.append(f"champ manquant : {key}")
    if errors:
        return errors

    rooms = plan["rooms"]
    by_name = {r["name"]: r for r in rooms if "name" in r}

    # 2. Pièces : champs, tailles positives, noms uniques
    names = set()
    for r in rooms:
        for k in ("name", "x", "y", "w", "d"):
            if k not in r:
                errors.append(f"pièce incomplète (champ {k} manquant) : {r}")
        if any(k not in r for k in ("name", "x", "y", "w", "d")):
            return errors
        if r["w"] <= 0 or r["d"] <= 0:
            errors.append(f"pièce {r['name']} : taille nulle ou négative")
        if r["name"] in names:
            errors.append(f"nom de pièce en double : {r['name']}")
        names.add(r["name"])

    # 3. Pièces qui se chevauchent
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            if (a["x"] < b["x"] + b["w"] - EPS and b["x"] < a["x"] + a["w"] - EPS
                    and a["y"] < b["y"] + b["d"] - EPS and b["y"] < a["y"] + a["d"] - EPS):
                errors.append(f"les pièces {a['name']} et {b['name']} se chevauchent")

    # 4. Portes : sur un vrai mur, avec la place pour passer
    for i, door in enumerate(plan["doors"]):
        ok = False
        for r in rooms:
            if door["wall"] == "vertical":
                on_edge = abs(door["x"] - r["x"]) < EPS or abs(door["x"] - (r["x"] + r["w"])) < EPS
                fits = r["y"] + DOOR_W / 2 <= door["y"] <= r["y"] + r["d"] - DOOR_W / 2
            elif door["wall"] == "horizontal":
                on_edge = abs(door["y"] - r["y"]) < EPS or abs(door["y"] - (r["y"] + r["d"])) < EPS
                fits = r["x"] + DOOR_W / 2 <= door["x"] <= r["x"] + r["w"] - DOOR_W / 2
            else:
                errors.append(f"porte {i} : wall doit être 'vertical' ou 'horizontal'")
                ok = True
                break
            if on_edge and fits:
                ok = True
        if not ok:
            errors.append(f"porte {i} en ({door['x']}, {door['y']}) : pas sur un mur, ou trop près d'un coin")

    # 5. Trajet de caméra : points dans une pièce
    path = plan["camera_path"]
    if len(path) < 2:
        errors.append("camera_path : il faut au moins 2 points")
        return errors
    for i, (px, py) in enumerate(path):
        if room_at(rooms, px, py) is None:
            where = "; ".join(f"{r['name']} : x {r['x']} à {r['x'] + r['w']}, y {r['y']} à {r['y'] + r['d']}"
                              for r in rooms)
            errors.append(f"camera_path point {i} ({px}, {py}) : en dehors de toute pièce "
                          f"(garde une marge de 0.3 m avec les murs). Pièces : {where}")

    # 6. Trajet de caméra : un changement de pièce doit passer par une porte
    visited = set()
    for i in range(len(path) - 1):
        (x0, y0), (x1, y1) = path[i], path[i + 1]
        steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.05))
        prev = room_at(rooms, x0, y0)
        visited.add(prev)
        for s in range(1, steps + 1):
            t = s / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            cur = room_at(rooms, x, y)
            if cur != prev and prev is not None and cur is not None:
                near = any(math.hypot(x - d["x"], y - d["y"]) <= DOOR_W / 2 + 0.1
                           for d in plan["doors"])
                if not near:
                    errors.append(f"la caméra passe de {prev} à {cur} en ({x:.1f}, {y:.1f}) sans porte : "
                                  + door_hint(by_name[prev], by_name[cur], plan["doors"]))
            prev = cur
            visited.add(cur)

    # 7. La caméra doit visiter toutes les pièces
    for r in rooms:
        if r["name"] not in visited:
            cx, cy = round(r["x"] + r["w"] / 2, 2), round(r["y"] + r["d"] / 2, 2)
            near = [n for n in rooms if n is not r and shared_wall(r, n)]
            near.sort(key=lambda n: n["name"] not in visited)   # voisines déjà visitées d'abord
            if near:
                how = (door_hint(near[0], r, plan["doors"])
                       + f", puis ajoute un point à l'intérieur de {r['name']}, par exemple [{cx}, {cy}]")
            else:
                how = f"aucune pièce voisine : {r['name']} doit toucher une autre pièce"
            errors.append(f"la caméra ne visite jamais la pièce {r['name']} : {how}")

    return errors


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "plan.json"
    with open(path) as f:
        plan = json.load(f)
    errs = validate(plan)
    if errs:
        print("Plan invalide :")
        for e in errs:
            print(" -", e)
        sys.exit(1)
    print("Plan valide :", len(plan["rooms"]), "pièces,", len(plan["doors"]), "portes")
