# floorplan-walkthrough

Generate a 3D house and a video walkthrough from a text description or a JSON floor plan, with a scripted Blender pipeline. Free and local: no paid AI service needed.

![demo](demo.gif)

## Pipeline

```
"a house with a living room, a kitchen and a bedroom"
        |
        v   generate_plan.py   (local LLM via Ollama + validate-and-repair loop)
   plan.json
        |
        v   run.sh
validate_plan -> build_house -> doors -> add_camera -> style -> render_video -> walkthrough.mp4
```

| Step | Script | What it does |
|------|--------|--------------|
| 0 | `generate_plan.py` | Turns a text description into `rooms` and `doors` with a small local LLM, then loops: generate, validate, send the errors back to the model, retry (4 tries max) |
| 1 | `validate_plan.py` | Checks the plan: no overlapping rooms, doors on real walls, every room visited by the camera, no wall crossed without a door |
| 2 | `build_house.py` | Builds a floor and 4 walls per room in Blender (`bpy`) |
| 3 | `doors.py` | Cuts door openings with Boolean modifiers |
| 4 | `camera_path.py` / `add_camera.py` | Computes a tour of all rooms through the doors (depth-first search), then animates a camera at eye height (1.5 m, 1.5 m/s) |
| 5 | `style.py` | Wide-angle lens, colors, sky background |
| 6 | `render_video.py` | Renders the animation (Workbench engine) and `ffmpeg` assembles the MP4 |

## Requirements

- [Blender](https://www.blender.org/download/) (tested with 5.3)
- `ffmpeg`
- Python 3
- For text generation only: [Ollama](https://ollama.com) and a small model (`ollama pull qwen2.5:3b`)

## Run it

From the example plan:

```
./run.sh
```

From a text description:

```
python3 generate_plan.py "a house with a living room, a kitchen and a bedroom"
cp plan_generated.json plan.json
./run.sh
```

Set `BLENDER=/path/to/blender` if Blender is not in `/Applications`. The output is `walkthrough.mp4`.

## Plan format

```json
{
  "wall_height": 2.7,
  "wall_thickness": 0.15,
  "rooms": [{"name": "living", "x": 0, "y": 0, "w": 6, "d": 4}],
  "doors": [{"x": 6, "y": 2, "wall": "vertical"}],
  "camera_path": [[1, 2], [5, 2]]
}
```

Rooms are rectangles in meters (`x`, `y` = bottom-left corner, `w` along x, `d` along y). A door sits on a wall shared by two rooms (`vertical` = wall at constant x). `camera_path` can be written by hand, or computed with `python3 camera_path.py plan.json`.

## How the text generation stays reliable

A 3B-parameter model cannot be trusted to produce a correct floor plan, so the pipeline does not trust it:

1. The model's output is forced into a JSON schema (rooms and doors only).
2. The code computes the camera path, so the model does not have to do spatial reasoning for it.
3. `validate_plan.py` checks the geometry, and `room_check.py` checks that the rooms asked for in the description are present.
4. Errors are sent back to the model with the exact fix to apply (door coordinates, missing room), for up to 4 tries. If it still fails, the script stops instead of producing a broken video.

## Tests

```
pip install pytest
pytest -q
```

## Limitations

- Rooms are axis-aligned rectangles.
- The room check only knows a fixed vocabulary (living room, kitchen, bedroom, bathroom, office, terrace, garage, hallway, dining room) in French and English.
- Validation guarantees a consistent plan, not a good-looking one (room proportions, layout quality).
- A 3B model sometimes fails after 4 tries; a larger model works better but needs more RAM.
- Flat-colored Workbench rendering: no furniture, no textures, no lighting.

## Ideas for next steps

- Furniture and materials, with a more realistic render engine
- Read the plan from an image
- A web interface: text box, 2D plan preview, video player
