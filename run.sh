#!/usr/bin/env bash
# Pipeline : plan.json -> validation -> maison 3D -> portes -> caméra -> couleurs -> vidéo
set -e
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"

# --python-exit-code 1 : si un script Python plante, on s'arrête (sinon Blender dit "OK")
run_blender() { "$BLENDER" --background --python-exit-code 1 --python "$1"; }

python3 validate_plan.py plan.json
run_blender build_house.py
run_blender doors.py
run_blender add_camera.py
run_blender style.py
rm -rf frames
run_blender render_video.py

# Si Blender a écrit des PNG, on les assemble en MP4
if [ -d frames ]; then
  ffmpeg -y -loglevel error -framerate 24 -i frames/f_%04d.png \
    -c:v libx264 -pix_fmt yuv420p walkthrough.mp4
fi
echo "Terminé : walkthrough.mp4"
