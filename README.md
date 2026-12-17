# floorplan-walkthrough

Describe a house in plain text, get a floor plan, and render a video walkthrough of it. A local text-to-3D-tour pipeline built with a small LLM, Blender and FastAPI. Free, no paid AI service.

![demo](demo.gif)

## Screenshots

![Plan preview](docs/plan.png)

![Rendered walkthrough](docs/video.png)

## How it works

```
text description
   |  generate_plan.py   local LLM (Ollama) + validate-and-repair loop
   v
floor plan (rooms + doors) ---> camera path computed by code
   |  run.sh
   v
validate -> build house -> cut doors -> animate camera -> style -> render -> ffmpeg
   v
walkthrough.mp4
```

| Step | Script | What it does |
|------|--------|--------------|
| 0 | `generate_plan.py` | Small local LLM turns a description into `rooms` and `doors`, then loops: generate, validate, send the errors back, retry (4 tries max) |
| 1 | `validate_plan.py` | Rooms do not overlap, doors sit on real walls, the camera visits every room and only crosses walls through doors |
| 2 | `build_house.py` | A floor and 4 walls per room in Blender (`bpy`) |
| 3 | `doors.py` | Door openings cut with Boolean modifiers |
| 4 | `camera_path.py`, `add_camera.py` | A tour of all rooms through the doors (depth-first search), animated at eye height (1.5 m, 1.5 m/s) |
| 5 | `style.py` | Wide-angle lens, colors, sky |
| 6 | `render_video.py` | Workbench render, `ffmpeg` assembles the MP4 |

## Requirements

- Python 3 and `pip install -r requirements.txt`
- [Blender](https://www.blender.org/download/) (tested with 5.3) and `ffmpeg`
- [Ollama](https://ollama.com) with a small model: `ollama pull qwen2.5:3b`

## Run the web app

```
uvicorn api:app
```

Open http://127.0.0.1:8000/, describe a house, check the plan preview, then generate the video. Set `BLENDER=/path/to/blender` if Blender is not in `/Applications`.

## Run from the command line

```
python3 generate_plan.py "a house with a living room, a kitchen and a bedroom"
cp plan_generated.json plan.json
./run.sh            # or: ./run.sh some_folder   (work in another folder)
```

## API

| Route | What it does |
|-------|--------------|
| `POST /plans` | `{"description": "..."}` returns a validated plan (10 to 60 s) |
| `POST /jobs` | `{"plan": {...}}` validates the plan, queues a render, returns an `id` right away (202) |
| `GET /jobs/{id}` | `queued`, `running`, `done` or `failed` (with the end of the log) |
| `GET /jobs/{id}/video` | The MP4 once the job is `done` |

Renders run one at a time in the background. Each job has its own folder in `jobs/` with a `status.json`, so the state survives a server restart (jobs interrupted by a restart are marked as failed).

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

Rooms are rectangles in meters (`x`, `y` = bottom-left corner). A door sits on a wall shared by two rooms (`vertical` = wall at constant x). `camera_path` is optional: it is computed automatically when missing.

## How the text generation stays reliable

A 3B-parameter model cannot be trusted to produce a correct floor plan, so the pipeline does not trust it:

1. The output is forced into a JSON schema (rooms and doors only).
2. The code computes the camera path, so the model does not need spatial reasoning for it.
3. `validate_plan.py` checks the geometry and `room_check.py` checks that the rooms asked for in the description are present.
4. Errors go back to the model with the exact fix and the current doors (without that reminder, the model replaced its doors instead of adding one). After 4 failed tries the request ends with a clear error instead of a broken video.

## Security notes

- The plan preview is drawn with `textContent`, never `innerHTML`: room names come from an LLM and are treated as untrusted text.
- Job ids are random 32-character hex strings and are checked before touching the file system.
- Plans are limited in size, and every plan is validated before a render starts.
- There is no authentication or rate limiting: this is meant to run locally, not to be exposed on the internet.

## Tests

```
pytest -q
```

The API tests replace the model and the renderer with fakes, so they need neither Ollama nor Blender.

## Limitations

- Rooms are axis-aligned rectangles.
- The room check only knows a fixed vocabulary (living room, kitchen, bedroom, bathroom, office, terrace, garage, hallway, dining room) in French and English.
- Validation guarantees a consistent plan, not a good-looking one.
- A 3B model sometimes fails after 4 tries; a larger model works better but needs more RAM.
- Flat-colored Workbench rendering: no furniture, no textures.

## Ideas for next steps

- Show the model's attempts and errors in the web page
- A plan editor (drag rooms, live validation)
- Furniture and a more realistic render engine
