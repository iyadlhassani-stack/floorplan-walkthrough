import json
import bpy

# 1. Lire le plan
with open("plan.json") as f:
    plan = json.load(f)

H = plan["wall_height"]
T = plan["wall_thickness"]

# 2. Repartir d'une scène vide
bpy.ops.wm.read_factory_settings(use_empty=True)

def add_wall(name, cx, cy, sx, sy):
    bpy.ops.mesh.primitive_cube_add(location=(cx, cy, H / 2))
    wall = bpy.context.object
    wall.name = name
    wall.scale = (sx / 2, sy / 2, H / 2)

# 3. Un sol et 4 murs par pièce
for room in plan["rooms"]:
    x, y, w, d = room["x"], room["y"], room["w"], room["d"]
    n = room["name"]
    cx = x + w / 2
    cy = y + d / 2

    bpy.ops.mesh.primitive_cube_add(location=(cx, cy, -0.05))
    floor = bpy.context.object
    floor.name = "floor_" + n
    floor.scale = (w / 2, d / 2, 0.05)

    add_wall(f"wall_{n}_south", cx, y,     w, T)
    add_wall(f"wall_{n}_north", cx, y + d, w, T)
    add_wall(f"wall_{n}_west",  x,     cy, T, d)
    add_wall(f"wall_{n}_east",  x + w, cy, T, d)

# 4. Sauvegarder la scène
bpy.ops.wm.save_as_mainfile(filepath="house.blend")
print("OK:", len(plan["rooms"]), "pièces créées")
