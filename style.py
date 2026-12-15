import bpy

bpy.ops.wm.open_mainfile(filepath="house_cam.blend")
scene = bpy.context.scene

# Grand-angle : voir plus de pièce (18 mm ~ 90 degrés)
scene.camera.data.lens = 18

# Workbench : utiliser la couleur de chaque objet
scene.display.shading.color_type = "OBJECT"

for obj in scene.objects:
    if obj.name.startswith("floor_"):
        obj.color = (0.72, 0.55, 0.35, 1)   # bois clair
    elif obj.name.startswith("wall_"):
        obj.color = (0.95, 0.94, 0.90, 1)   # blanc cassé

world = bpy.data.worlds.new("sky")
world.color = (0.55, 0.75, 0.95)
scene.world = world

bpy.ops.wm.save_as_mainfile(filepath="house_styled.blend")
print("OK: couleurs appliquées")
