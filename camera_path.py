"""Calcule automatiquement le trajet de caméra : une visite de chaque pièce par les portes."""
import json
import math
import sys

from validate_plan import room_at


def _center(room):
    return [round(room["x"] + room["w"] / 2, 2), round(room["y"] + room["d"] / 2, 2)]


def _connections(plan):
    """Pour chaque pièce, la liste de (pièce voisine, point de la porte) via les portes."""
    rooms = plan["rooms"]
    adj = {r["name"]: [] for r in rooms}
    for d in plan["doors"]:
        if d["wall"] == "vertical":
            a = room_at(rooms, d["x"] - 0.1, d["y"])
            b = room_at(rooms, d["x"] + 0.1, d["y"])
        else:
            a = room_at(rooms, d["x"], d["y"] - 0.1)
            b = room_at(rooms, d["x"], d["y"] + 0.1)
        if a and b and a != b:
            adj[a].append((b, [d["x"], d["y"]]))
            adj[b].append((a, [d["x"], d["y"]]))
    return adj


def auto_path(plan):
    """Liste de points [x, y] : centre de pièce -> porte -> centre de pièce -> ..."""
    rooms = plan["rooms"]
    if not rooms:
        return []
    adj = _connections(plan)
    centers = {r["name"]: _center(r) for r in rooms}

    # Départ : une pièce "au bout" de la maison (une seule porte), sinon la première
    start = next((r["name"] for r in rooms if len(adj[r["name"]]) == 1), rooms[0]["name"])

    # Pièces atteignables depuis le départ en passant par des portes
    reach, todo = {start}, [start]
    while todo:
        for nb, _ in adj[todo.pop()]:
            if nb not in reach:
                reach.add(nb)
                todo.append(nb)

    points, visited = [], set()

    def dfs(name):
        visited.add(name)
        points.append(centers[name])
        for nb, door in adj[name]:
            if nb not in visited:
                points.append(door)
                dfs(nb)
                if len(visited) < len(reach):   # il reste des pièces : on revient en arrière
                    points.append(door)
                    points.append(centers[name])

    dfs(start)

    # On retire les points trop proches (la caméra a besoin de distance entre deux points)
    path = []
    for p in points:
        if not path or math.dist(p, path[-1]) >= 0.3:
            path.append(p)

    if len(path) < 2:   # une seule pièce : on traverse la pièce
        r = next(r for r in rooms if r["name"] == start)
        cy = round(r["y"] + r["d"] / 2, 2)
        path = [[round(r["x"] + r["w"] * 0.25, 2), cy], [round(r["x"] + r["w"] * 0.75, 2), cy]]
    return path


if __name__ == "__main__":
    file = sys.argv[1] if len(sys.argv) > 1 else "plan.json"
    with open(file) as f:
        plan = json.load(f)
    plan["camera_path"] = auto_path(plan)
    with open(file, "w") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    print("camera_path recalculé :", len(plan["camera_path"]), "points dans", file)
