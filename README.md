# floorplan-walkthrough

Generate a 3D house and a video walkthrough from a simple JSON floor plan, with a scripted Blender pipeline. Free, local, no AI service needed.

![demo](demo.gif)

## How it works

```
plan.json -> build_house.py -> doors.py -> add_camera.py -> style.py -> render_video.py -> walkthrough.mp4
```

| Step | Script | What it does |
|------|--------|--------------|
| 1 | `build_house.py` | Reads the rooms and builds a floor and 4 walls per room |
| 2 | `doors.py` | Cuts door openings with Boolean modifiers |
| 3 | `add_camera.py` | Animates a camera at eye height (1.5 m) along `camera_path`, speed 1.5 m/s |
| 4 | `style.py` | Wide-angle lens, colors, sky background |
| 5 | `render_video.py` | Renders the animation (Workbench engine) |

## Run it

Requirements: [Blender](https://www.blender.org/download/) and `ffmpeg`.

```
./run.sh
```

Set `BLENDER=/path/to/blender` if Blender is not in `/Applications`.

## Edit the plan

Everything is described in `plan.json`: rooms (`x`, `y`, `w`, `d` in meters), doors, and the camera path. Change the numbers, run `./run.sh` again.

## Credits

Inspired by a workflow shared by [@benmouad.ai](https://www.instagram.com/benmouad.ai/) (floor plan to 3D house to video using Claude, Blender and Higgsfield). This repo is a free, scripted and reproducible version of the 3D and camera part.

## Ideas for next steps

- Read the plan from an image
- Stylize each room with an image model (local or API)
- Furniture and textures
