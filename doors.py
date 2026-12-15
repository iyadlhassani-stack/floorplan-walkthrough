import json
import bpy

with open("plan.json") as f:
    plan = json.load(f)

DOOR_W = 1.0   # largeur de la porte (m)
DOOR_H = 2.1   # hauteur de la porte (m)
CUT = 0.6      # épaisseur du "poinçon" (plus grand que le mur)

bpy.ops.wm.open_mainfile(filepath="house.blend")

walls = [o for o in bpy.data.objects if o.name.startswith("wall_")]

for i, door in enumerate(plan["doors"]):
    # Le poinçon : un cube qui traverse le mur à l'endroit de la porte
    if door["wall"] == "vertical":
        size = (CUT, DOOR_W, DOOR_H)
    else:
        size = (DOOR_W, CUT, DOOR_H)
    bpy.ops.mesh.primitive_cube_add(location=(door["x"], door["y"], DOOR_H / 2))
    cutter = bpy.context.object
    cutter.name = f"door_cutter_{i}"
    cutter.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    cutter.hide_render = True       # invisible au rendu
    cutter.display_type = "WIRE"

    # Chaque mur est percé par ce poinçon (modificateur Boolean)
    for wall in walls:
        mod = wall.modifiers.new(name=f"door_{i}", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter

bpy.ops.wm.save_as_mainfile(filepath="house.blend")
print("OK:", len(plan["doors"]), "portes percées")
