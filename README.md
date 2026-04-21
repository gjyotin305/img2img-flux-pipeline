# img2img-flux-pipeline

A fully observable, high-availability image-to-image generation pipeline powered by [FLUX](https://github.com/black-forest-labs/flux). Built for production MLOps workflows with W&B logging, session-based auth, multi-worker load balancing, and a React frontend.

---
## Demo Video

[Watch Demo Video](https://drive.google.com/file/d/1IuYdDtNkydg-gTgKwdbmapFceNPhx2LF/view?usp=sharing)


## Architecture

```
┌─────────────────────────────────────────────┐
│                  Client                      │
│           React + Vite Frontend              │
│               (port 7887)                    │
└──────────────────┬──────────────────────────┘
                   │ HTTP
┌──────────────────▼──────────────────────────┐
│              Nginx Load Balancer             │
│                 (port 7894)                  │
│     Round-robin across backend workers       │
└──────────┬───────────────────────┬──────────┘
           │                       │
┌──────────▼────────┐   ┌──────────▼────────┐
│  Backend Worker 1 │   │  Backend Worker 2  │
│  FastAPI + FLUX   │   │  FastAPI + FLUX    │
│   (port 7899)     │   │   (port 7901)      │
└───────────────────┘   └───────────────────┘
```

---

## Features

- **FLUX img2img generation** — text-conditioned image transformation via `FluxImg2ImgPipeline` (dev/schnell) and `Flux2KleinPipeline` (Klein models)
- **Multi-reference image support** — generate from multiple reference images simultaneously (Klein models only)
- **Session-based auth** — signup, login, logout with SQLite-backed token sessions
- **W&B observability** — all generations logged to Weights & Biases with input/output images and hyperparameters
- **Nginx load balancer** — round-robin across multiple GPU workers with automatic failover
- **React frontend** — drag-and-drop image upload, advanced parameter controls, prompt templates, multi-image mode
- **Docker support** — containerised frontend (Nginx + Vite build) and backend (PyTorch CUDA)

---

## Project Structure

```
img2img-flux-pipeline/
├── backend/
│   ├── server.py            # FastAPI app — all API endpoints
│   ├── pipeline.py          # FluxImg2Img wrapper (single + multi-image)
│   ├── auth.py              # Signup / login / logout (SQLite)
│   ├── utils.py             # Base64, bytes→PIL, dimension helpers
│   ├── requirements.txt     # Python dependencies (CUDA 12.1)
│   └── Dockerfile.backend   # PyTorch CUDA container
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Root app, routing, health check
│   │   ├── AuthPage.jsx     # Login / signup page
│   │   ├── MultiPage.jsx    # Multi-reference image generation
│   │   └── PromptTemplates.jsx  # Prompt template picker
│   ├── vite.config.js       # Vite config with API proxy
│   ├── Dockerfile.frontend  # Nginx + Vite production build
│   └── nginx.conf           # SPA routing + API proxy
├── nginx_setup/
│   ├── nginx.conf           # Load balancer config (round-robin, 2 workers)
│   └── Dockerfile           # Nginx load balancer container
└── test_inference.sh        # Load test script (5 concurrent requests)
```

---

## API Reference

### Auth

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/signup` | Register a new user |
| POST | `/auth/login` | Login and receive a session token |
| POST | `/auth/logout` | Invalidate a session token |

**Request body (signup / login):**
```json
{ "username": "alice", "password": "secret" }
```

**Login response:**
```json
{ "token": "<uuid>", "username": "alice" }
```

---

### Generation

All generate endpoints require a valid `token` from `/auth/login` and return a raw **PNG** image.

#### `POST /generate`
Single image via JSON body with base64-encoded source image.

```json
{
  "prompt": "a futuristic city at sunset",
  "image_b64": "<base64-string>",
  "strength": 0.75,
  "num_inference_steps": 20,
  "guidance_scale": 4.0,
  "seed": 42,
  "width": 512,
  "height": 512,
  "token": "<session-token>"
}
```

#### `POST /generate/upload`
Single image via multipart form upload.

| Field | Type | Default |
|-------|------|---------|
| `file` | image file | required |
| `prompt` | string | required |
| `strength` | float | 0.75 |
| `num_inference_steps` | int | 20 |
| `guidance_scale` | float | 4.0 |
| `seed` | int | null |
| `width` | int | required |
| `height` | int | required |
| `token` | string | required |

#### `POST /generate/multi` *(Klein models only)*
Generate from multiple reference images via JSON body. `images_b64` is a list of base64 strings.

#### `POST /generate/multi/upload` *(Klein models only)*
Generate from multiple reference images via multipart form upload. `files` is a list of image files.

---

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Returns `{"status": "ok"}` once pipeline is loaded |

---

## Models

| Model | Pipeline Class | Strength param | Notes |
|-------|---------------|----------------|-------|
| `black-forest-labs/FLUX.1-dev` | `FluxImg2ImgPipeline` | Yes | General img2img |
| `black-forest-labs/FLUX.1-schnell` | `FluxImg2ImgPipeline` | Yes | Fast, max 4 steps |
| `black-forest-labs/FLUX.2-klein-*` | `Flux2KleinPipeline` | No | Multi-ref support |

Set the model via the `MODEL_ID` environment variable.

**VRAM guidance (tested on GTX 1080Ti, 11 GB):**
- Safe up to **768×768** (~7–8 GB peak with VAE tiling + xformers)
- **1024×1024** will likely OOM
- Recommended: `512×512` or `768×768`

---

## Setup & Running

### Backend

```bash
cd backend
pip install -r requirements.txt

# Set environment variables
export MODEL_ID="black-forest-labs/FLUX.2-klein-base-4B"
export DEVICE="cuda"
export PORT=7899
export DB_PATH=/path/to/data/users.db
export WANDB_API_KEY=<your-key>   # optional

python -m uvicorn backend.server:app --host 0.0.0.0 --port 7899
```

### Frontend (dev)

```bash
cd frontend
npm install
npm run dev    # runs on port 7887
```

### Frontend (production build)

```bash
npm run build   # outputs to dist/
```

### Nginx Load Balancer

Edit `nginx_setup/nginx.conf` to point to your worker IPs/ports, then:

```bash
docker build -t flux-nginx nginx_setup/
docker run -p 7894:7894 flux-nginx
```

---

## Docker

### Backend
```bash
docker build -f backend/Dockerfile.backend -t flux-backend ./backend
docker run --gpus all -p 7899:7899 \
  -e MODEL_ID="black-forest-labs/FLUX.2-klein-base-4B" \
  -e WANDB_API_KEY=<key> \
  -v /path/to/data:/app/data \
  flux-backend
```

### Frontend
```bash
docker build -f frontend/Dockerfile.frontend -t flux-frontend ./frontend
docker run -p 80:80 flux-frontend
```

---

## Load Testing

Run 5 concurrent inference requests against the API:

```bash
bash test_inference.sh [path/to/input.png]
```

If no image is provided, a placeholder 512×512 blue image is generated automatically. Outputs are saved as `test_output_1.png` … `test_output_5.png`.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MODEL_ID` | `black-forest-labs/FLUX.2-klein-base-4B` | HuggingFace model ID |
| `DEVICE` | `cuda` | `cuda` or `cpu` |
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `7899` | Server port |
| `DB_PATH` | `/home/.../data/users.db` | SQLite database path |
| `WANDB_API_KEY` | — | W&B API key (optional) |

---

## Observability

All generation requests are logged to **Weights & Biases** under the project `DEMO_MLOPS_LOGGING`. Each log entry includes:

- Username
- Prompt
- Hyperparameters (strength, steps, guidance scale, seed, dimensions)
- Input and output images (as W&B Image objects)
