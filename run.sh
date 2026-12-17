#!/usr/bin/env bash
# Pipeline : plan.json -> validation -> maison 3D -> portes -> caméra -> couleurs -> vidéo
# Usage : ./run.sh [dossier_de_travail]
#   Les fichiers (plan.json, house.blend, frames/, walkthrough.mp4) sont lus et écrits dans
#   le dossier de travail (par défaut : le dossier courant). Les scripts restent ici.
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
cd "${1:-.}"

# --python-exit-code 1 : si un script Python plante, on s'arrête (sinon Blender dit "OK")
run_blender() { "$BLENDER" --background --python-exit-code 1 --python "$SCRIPT_DIR/$1"; }

python3 "$SCRIPT_DIR/validate_plan.py" plan.json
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
