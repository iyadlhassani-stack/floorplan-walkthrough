import json
import math
import bpy

with open("plan.json") as f:
    plan = json.load(f)

EYE = 1.5      # hauteur des yeux (m)
SPEED = 1.5    # vitesse de marche (m/s)
FPS = 24

bpy.ops.wm.open_mainfile(filepath="house.blend")
scene = bpy.context.scene
scene.render.fps = FPS

# Créer la caméra et la définir comme caméra active
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

# Un "keyframe" (position + orientation) par point du trajet
pts = plan["camera_path"]
frame = 1
prev_angle = None
for i, (px, py) in enumerate(pts):
    j = min(i, len(pts) - 2)  # segment qui part de ce point
    dx = pts[j + 1][0] - pts[j][0]
    dy = pts[j + 1][1] - pts[j][1]
    angle = math.atan2(dy, dx)

    # Éviter les tours complets : on choisit l'angle équivalent le plus proche du précédent
    if prev_angle is not None:
        while angle - prev_angle > math.pi:
            angle -= 2 * math.pi
        while angle - prev_angle < -math.pi:
            angle += 2 * math.pi
    prev_angle = angle

    cam.location = (px, py, EYE)
    cam.rotation_euler = (math.pi / 2, 0, angle - math.pi / 2)
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)

    if i < len(pts) - 1:
        length = math.hypot(dx, dy)
        frame += max(1, round(length / SPEED * FPS))

scene.frame_start = 1
scene.frame_end = frame

bpy.ops.wm.save_as_mainfile(filepath="house_cam.blend")
print("OK: caméra animée sur", frame, "images,", round(frame / FPS, 1), "secondes")
