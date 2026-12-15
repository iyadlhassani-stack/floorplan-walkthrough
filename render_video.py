import bpy

bpy.ops.wm.open_mainfile(filepath="house_styled.blend")
scene = bpy.context.scene

# Moteur rapide et résolution HD
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100

try:
    # Sortie directe en vidéo MP4 (H.264)
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = "//walkthrough.mp4"
    mode = "video"
except TypeError:
    # Plan B : une image PNG par frame, à assembler ensuite avec ffmpeg
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//frames/f_"
    mode = "png"

bpy.ops.render.render(animation=True)
print("OK: rendu terminé, mode =", mode)
