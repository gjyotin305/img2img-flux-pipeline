import io
import logging
import os
from contextlib import asynccontextmanager
from typing import List, Optional

import torch
import uvicorn
import wandb
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from PIL import Image
from pydantic import BaseModel, Field

from . import auth
from .pipeline import FluxImg2Img
from .utils import base64_to_pil, bytes_to_pil, snap_to_multiple

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

_pipeline: Optional[FluxImg2Img] = None
_wandb_run = None
_active_requests: int = 0


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline, _wandb_run
    model_id = os.getenv("MODEL_ID", "black-forest-labs/FLUX.2-klein-base-4B")
    device = os.getenv("DEVICE", "cuda" if torch.cuda.is_available() else "cpu")

    logger.info("Initialising pipeline (model=%s, device=%s) …", model_id, device)
    _pipeline = FluxImg2Img(model_id=model_id, device=device)
    logger.info("Pipeline ready — server accepting requests.")

    try:
        wandb_key = os.getenv("WANDB_API_KEY")
        if wandb_key:
            wandb.login(key=wandb_key)
        _wandb_run = wandb.init(project="DEMO_MLOPS_LOGGING", resume="allow")
        logger.info("W&B run initialised: %s", _wandb_run.url)
    except Exception as exc:
        logger.warning("W&B init failed (logging disabled): %s", exc)

    yield

    if _wandb_run:
        _wandb_run.finish()
    del _pipeline


app = FastAPI(
    title="Flux Img2Img API",
    description="Text-conditioned image-to-image generation via FLUX.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Auth models ──────────────────────────────────────────────────────────────

class AuthRequest(BaseModel):
    username: str
    password: str


class LogoutRequest(BaseModel):
    token: str


# ── Auth endpoints ───────────────────────────────────────────────────────────

@app.post("/auth/signup")
async def signup(body: AuthRequest):
    try:
        auth.signup(body.username, body.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"ok": True}


@app.post("/auth/login")
async def login(body: AuthRequest):
    try:
        token = auth.login(body.username, body.password)
    except ValueError as exc:
        raise HTTPException(401, str(exc))
    return {"token": token, "username": body.username}


@app.post("/auth/logout")
async def logout(body: LogoutRequest):
    auth.logout(body.token)
    return {"ok": True}


# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    if _pipeline is None:
        raise HTTPException(503, detail={"status": "unavailable", "reason": "pipeline_not_loaded"})
    if _active_requests > 0:
        raise HTTPException(503, detail={"status": "busy", "active_requests": _active_requests})
    return {"status": "ready", "active_requests": 0}


# ── W&B helper ───────────────────────────────────────────────────────────────

def _log_wandb(
    username: str,
    prompt: str,
    strength: float,
    num_inference_steps: int,
    guidance_scale: float,
    seed: Optional[int],
    width: int,
    height: int,
    input_image: Image.Image,
    output_image: Image.Image,
) -> None:
    if _wandb_run is None:
        return
    try:
        table = wandb.Table(columns=["username", "prompt", "strength", "num_inference_steps", "guidance_scale", "seed", "width", "height", "input", "output"])
        table.add_data(username, prompt, strength, num_inference_steps, guidance_scale, seed, width, height, wandb.Image(input_image), wandb.Image(output_image))
        _wandb_run.log({"generations": table})
    except Exception as exc:
        logger.warning("W&B log failed: %s", exc)


# ── Generate endpoints ───────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    prompt: str = Field(..., description="Text prompt that conditions the output.")
    image_b64: str = Field(..., description="Source image as a base64 string (data-URI or raw).")
    num_inference_steps: int = Field(20, ge=1, le=100)
    guidance_scale: float = Field(4.0, ge=0.0, le=20.0)
    seed: Optional[int] = Field(None)
    width: int = Field(..., ge=128, le=1024)
    height: int = Field(..., ge=128, le=1024)
    token: str = Field(..., description="Session token from /auth/login.")


@app.post("/generate", response_class=StreamingResponse)
async def generate_json(body: GenerateRequest):
    """Generate via JSON body with a base64-encoded source image. Returns raw PNG."""
    global _active_requests
    if _pipeline is None:
        raise HTTPException(503, detail={"status": "unavailable", "reason": "pipeline_not_loaded"})
    if _active_requests > 0:
        raise HTTPException(503, detail={"status": "busy", "active_requests": _active_requests})

    username = auth.get_user(body.token)
    if username is None:
        raise HTTPException(401, "Invalid or expired session. Please log in again.")

    try:
        src_image = base64_to_pil(body.image_b64)
    except Exception as exc:
        raise HTTPException(400, f"Could not decode image_b64: {exc}") from exc

    w = snap_to_multiple(body.width)
    h = snap_to_multiple(body.height)

    _active_requests += 1
    try:
        output = _pipeline.generate(
            prompt=body.prompt,
            image=src_image,
            strength=body.strength,
            num_inference_steps=body.num_inference_steps,
            guidance_scale=body.guidance_scale,
            seed=body.seed,
            target_width=w,
            target_height=h,
        )
    except Exception as exc:
        logger.exception("Generation failed.")
        raise HTTPException(500, f"Generation error: {exc}") from exc
    finally:
        _active_requests -= 1

    _log_wandb(username, body.prompt, body.strength, body.num_inference_steps,
               body.guidance_scale, body.seed, w, h, src_image, output)

    buf = io.BytesIO()
    output.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@app.post("/generate/upload", response_class=StreamingResponse)
async def generate_upload(
    file: UploadFile = File(..., description="Source image file."),
    prompt: str = Form(..., description="Text prompt."),
    strength: float = Form(0.75),
    num_inference_steps: int = Form(20),
    guidance_scale: float = Form(4.0),
    seed: Optional[int] = Form(None),
    width: int = Form(..., description="Output width in pixels."),
    height: int = Form(..., description="Output height in pixels."),
    token: str = Form(..., description="Session token from /auth/login."),
):
    """Generate via multipart form upload. Returns raw PNG."""
    global _active_requests
    if _pipeline is None:
        raise HTTPException(503, detail={"status": "unavailable", "reason": "pipeline_not_loaded"})
    if _active_requests > 0:
        raise HTTPException(503, detail={"status": "busy", "active_requests": _active_requests})

    username = auth.get_user(token)
    if username is None:
        raise HTTPException(401, "Invalid or expired session. Please log in again.")

    try:
        raw = await file.read()
        src_image = bytes_to_pil(raw)
    except Exception as exc:
        raise HTTPException(400, f"Could not read uploaded image: {exc}") from exc

    w = snap_to_multiple(width)
    h = snap_to_multiple(height)

    _active_requests += 1
    try:
        output = _pipeline.generate(
            prompt=prompt,
            image=src_image,
            strength=strength,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            seed=seed,
            target_width=w,
            target_height=h,
        )
    except Exception as exc:
        logger.exception("Generation failed.")
        raise HTTPException(500, f"Generation error: {exc}") from exc
    finally:
        _active_requests -= 1

    _log_wandb(username, prompt, strength, num_inference_steps,
               guidance_scale, seed, w, h, src_image, output)

    buf = io.BytesIO()
    output.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


class GenerateMultiRequest(BaseModel):
    prompt: str = Field(...)
    images_b64: List[str] = Field(..., min_length=1)
    num_inference_steps: int = Field(20, ge=1, le=100)
    guidance_scale: float = Field(4.0, ge=0.0, le=20.0)
    seed: Optional[int] = Field(None)
    width: int = Field(..., ge=128, le=1024)
    height: int = Field(..., ge=128, le=1024)


@app.post("/generate/multi", response_class=StreamingResponse)
async def generate_multi_json(body: GenerateMultiRequest):
    """Generate from multiple reference images via JSON body. Klein models only. Returns raw PNG."""
    global _active_requests
    if _pipeline is None:
        raise HTTPException(503, detail={"status": "unavailable", "reason": "pipeline_not_loaded"})
    if _active_requests > 0:
        raise HTTPException(503, detail={"status": "busy", "active_requests": _active_requests})

    try:
        src_images = [base64_to_pil(b64) for b64 in body.images_b64]
    except Exception as exc:
        raise HTTPException(400, f"Could not decode one or more images_b64 entries: {exc}") from exc

    w = snap_to_multiple(body.width)
    h = snap_to_multiple(body.height)

    _active_requests += 1
    try:
        output = _pipeline.generate_multi_image(
            prompt=body.prompt,
            images=src_images,
            num_inference_steps=body.num_inference_steps,
            guidance_scale=body.guidance_scale,
            seed=body.seed,
            target_width=w,
            target_height=h,
        )
    except NotImplementedError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        logger.exception("Multi-image generation failed.")
        raise HTTPException(500, f"Generation error: {exc}") from exc
    finally:
        _active_requests -= 1

    buf = io.BytesIO()
    output.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@app.post("/generate/multi/upload", response_class=StreamingResponse)
async def generate_multi_upload(
    files: List[UploadFile] = File(...),
    prompt: str = Form(...),
    num_inference_steps: int = Form(20),
    guidance_scale: float = Form(4.0),
    seed: Optional[int] = Form(None),
    width: int = Form(...),
    height: int = Form(...),
):
    """Generate from multiple uploaded reference images. Klein models only. Returns raw PNG."""
    global _active_requests
    if _pipeline is None:
        raise HTTPException(503, detail={"status": "unavailable", "reason": "pipeline_not_loaded"})
    if _active_requests > 0:
        raise HTTPException(503, detail={"status": "busy", "active_requests": _active_requests})

    if not files:
        raise HTTPException(400, "At least one file must be provided.")

    try:
        src_images = [bytes_to_pil(await f.read()) for f in files]
    except Exception as exc:
        raise HTTPException(400, f"Could not read one or more uploaded images: {exc}") from exc

    w = snap_to_multiple(width)
    h = snap_to_multiple(height)

    _active_requests += 1
    try:
        output = _pipeline.generate_multi_image(
            prompt=prompt,
            images=src_images,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            seed=seed,
            target_width=w,
            target_height=h,
        )
    except NotImplementedError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        logger.exception("Multi-image upload generation failed.")
        raise HTTPException(500, f"Generation error: {exc}") from exc
    finally:
        _active_requests -= 1

    buf = io.BytesIO()
    output.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


if __name__ == "__main__":
    uvicorn.run(
        "server:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "7899")),
        reload=False,
    )
