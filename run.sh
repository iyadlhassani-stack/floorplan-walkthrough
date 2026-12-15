#!/usr/bin/env bash
# Pipeline : plan.json -> maison 3D -> portes -> caméra -> couleurs -> vidéo
set -e
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"

python3 validate_plan.py plan.json
$BLENDER --background --python build_house.py
$BLENDER --background --python doors.py
$BLENDER --background --python add_camera.py
$BLENDER --background --python style.py
rm -rf frames
$BLENDER --background --python render_video.py

# Si Blender a écrit des PNG, on les assemble en MP4
if [ -d frames ]; then
  ffmpeg -y -loglevel error -framerate 24 -i frames/f_%04d.png \
    -c:v libx264 -pix_fmt yuv420p walkthrough.mp4
fi
echo "Terminé : walkthrough.mp4"
