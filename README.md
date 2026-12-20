# floorplan-walkthrough

Describe a house in plain text, get a floor plan, and render a video walkthrough of it. A local text-to-3D-tour pipeline built with a small LLM, Blender and FastAPI. Free, no paid AI service.

**Features**

- Text to a validated floor plan: a small local LLM proposes, plain code checks the geometry and sends the errors back until the plan is valid
- The web page shows each attempt of the model live, with a drawing of its plan and the faulty doors in red
- Plan to 3D house in Blender to MP4 walkthrough, behind a REST API with background render jobs
- Runs locally and for free (Ollama, Blender, ffmpeg), with a Docker setup and a test suite

![demo](demo.gif)

## Screenshots

![Plan preview](docs/plan.png)

![Rendered walkthrough](docs/video.png)

![Live view of the model attempts](docs/essais.png)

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
| 0 | `generate_plan.py` | Small local LLM turns a description into `rooms` and `doors`, then loops: generate, validate, send the errors back, retry (4 tries by default) |
| 1 | `validate_plan.py` | Rooms do not overlap, doors sit on real walls, the camera visits every room and only crosses walls through doors |
| 2 | `build_house.py` | A floor and 4 walls per room in Blender (`bpy`) |
| 3 | `doors.py` | Door openings cut with Boolean modifiers |
| 4 | `camera_path.py`, `add_camera.py` | A tour of all rooms through the doors (depth-first search), animated at eye height (1.5 m, 1.5 m/s) |
| 5 | `style.py` | Wide-angle lens, colors, sky |
| 6 | `render_video.py` | Workbench render, `ffmpeg` assembles the MP4 |

## Requirements

- Python 3 and `pip install -r requirements.txt`
- [Blender](https://www.blender.org/download/) (tested with 5.3 on macOS and 4.3 in Docker) and `ffmpeg`
- [Ollama](https://ollama.com) with a small model: `ollama pull qwen2.5:3b` (a 7B model works better, see [Choosing the model](#choosing-the-model))

## Run the web app

```
uvicorn api:app
```

Open http://127.0.0.1:8000/, describe a house and check the plan preview, then generate the video. While the model works, the page lists each attempt with a small drawing of its plan and the errors it has to fix. Set `BLENDER=/path/to/blender` if Blender is not in `/Applications` (for example `/usr/bin/blender` on Linux).

## Run with Docker

```
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
```

Open http://127.0.0.1:8000. The compose file starts the app (Python, Blender and ffmpeg in one image) and an Ollama container. The port is bound to `127.0.0.1` because there is no authentication. `PLAN_MODEL` and `PLAN_MAX_TRIES` are passed through from your shell. For the 7B model, pull it with `docker compose exec ollama ollama pull qwen2.5:7b` and start with `PLAN_MODEL=qwen2.5:7b`. Rendering uses Mesa's software OpenGL, so no GPU is needed (it is slower).

On macOS, Docker cannot use the GPU, so Ollama in a container is slow. Reuse the Ollama installed on your machine instead:

```
OLLAMA_URL=http://host.docker.internal:11434/api/chat PLAN_MODEL=qwen2.5:7b PLAN_MAX_TRIES=8 docker compose up --build -d --no-deps app
```

## Run from the command line

```
python3 generate_plan.py "a house with a living room, a kitchen and a bedroom"
cp plan_generated.json plan.json
./run.sh            # or: ./run.sh some_folder   (work in another folder)
```

## API

| Route | What it does |
|-------|--------------|
| `POST /plans` | `{"description": "..."}` starts the generation in the background, returns an `id` right away (202) |
| `GET /plans/{id}` | `queued`, `running`, `done` or `failed`, with the attempts made so far (errors and proposed plan) and the plan once done |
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
4. Errors go back to the model with the exact fix and the current doors (without that reminder, the model replaced its doors instead of adding one). After `PLAN_MAX_TRIES` failed tries (4 by default) the request ends with a clear error instead of a broken video.
5. The temperature starts at 0.2 and rises by 0.15 after each failure (capped at 0.9) to push the model to explore instead of repeating itself. It helped little with the 3B model.
6. The web page shows every attempt live, with a small drawing of the plan the model proposed and the invalid doors in red: failures are visible instead of hidden behind a spinner.

## Choosing the model

| Variable | Default | Meaning |
|----------|---------|---------|
| `PLAN_MODEL` | `qwen2.5:3b` | Ollama model used to write the plan |
| `PLAN_MAX_TRIES` | `4` | Generate-validate-repair attempts before giving up |
| `BLENDER` | macOS app path | Blender executable |

```
ollama pull qwen2.5:7b
PLAN_MODEL=qwen2.5:7b PLAN_MAX_TRIES=8 uvicorn api:app
```

Observed on a MacBook M1 with 8 GB of RAM:

| Model | Result |
|-------|--------|
| `qwen2.5:3b` | 3 to 4 rooms: a valid plan within a few tries. 5 rooms (living room, kitchen, bedroom, office, bathroom): no valid plan in 12 tries. It repeats the same mistakes (a bathroom overlapping the bedroom, doors outside the walls). |
| `qwen2.5:7b` | 5 rooms: a valid plan within 8 tries (2 tries on the last run). About 5 GB of RAM, slower per try. |

More tries do not help a model that makes the same geometric mistake every time. Close other heavy apps before using the 7B model on 8 GB.

## Security notes

- The plan preview is drawn with `textContent`, never `innerHTML`: room names come from an LLM and are treated as untrusted text.
- Job ids are random 32-character hex strings and are checked before touching the file system.
- Plans are limited in size, and every plan is validated before a render starts.
- There is no authentication or rate limiting: this is meant to run locally, not to be exposed on the internet.
- In Docker, the port is published on `127.0.0.1` only and the app runs as a non-root user.

## Tests

```
pytest -q
```

39 tests cover plan validation, the room check, the camera path, the job queue, the API and the web page. The model and the renderer are replaced by fakes, so they need neither Ollama nor Blender.

## Limitations

- Rooms are axis-aligned rectangles.
- The room check only knows a fixed vocabulary (living room, kitchen, bedroom, bathroom, office, terrace, garage, hallway, dining room) in French and English.
- Validation guarantees a consistent plan, not a good-looking one.
- The 3B model gives up on houses with five rooms or more; the 7B model copes better but needs about 5 GB of RAM.
- Flat-colored Workbench rendering: no furniture, no textures.

## Ideas for next steps

- Let the model output only a graph of rooms and adjacencies ("living room touches kitchen") and place the rectangles and doors in code: the geometry would no longer depend on the model
- A plan editor (drag rooms, live validation)
- Furniture and a more realistic render engine

## Related work

- [Tell2Design](https://arxiv.org/abs/2311.15941): a dataset of floor plans paired with text descriptions.
- [HouseDiffusion](https://arxiv.org/abs/2211.13287): a diffusion model that generates a vector floor plan from a graph of rooms and doors (a bubble diagram).
- [ChatHouseDiffusion](https://arxiv.org/abs/2410.11908) and [HouseLLM / HouseTune](https://arxiv.org/abs/2411.12279): an LLM reads the request, a diffusion model produces the geometry.

This project follows the same idea with a lighter tool: the LLM proposes, and plain code checks and repairs the geometry. These research models need a GPU and a training dataset, so they are not used here.
