"""
FastAPI server exposing the Flux img2img pipeline.

Endpoints
---------
POST /generate
    Accepts a source image (upload or base64) + text prompt.
    Returns the generated image as a base64-encoded PNG in JSON.

GET  /health
    Liveness / readiness probe.

Environment variables
---------------------
MODEL_ID            HuggingFace repo ID  (default: black-forest-labs/FLUX.1-dev)
DEVICE              torch device string  (default: cuda)
CPU_OFFLOAD         "1" to enable model CPU offload
SEQUENTIAL_OFFLOAD  "1" to enable sequential CPU offload (lowest VRAM)
HOST                uvicorn bind host    (default: 0.0.0.0)
PORT                uvicorn bind port    (default: 8000)
"""

import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

import torch
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from pipeline import FluxImg2Img
from utils import base64_to_pil, bytes_to_pil, fit_dimensions, pil_to_base64

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global pipeline instance (initialised at startup)
# ---------------------------------------------------------------------------

_pipeline: Optional[FluxImg2Img] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline
    model_id = os.getenv("MODEL_ID", "black-forest-labs/FLUX.2-klein-4B")
    device = os.getenv("DEVICE", "cuda" if torch.cuda.is_available() else "cpu")
    cpu_offload = os.getenv("CPU_OFFLOAD", "0") == "1"
    # Sequential offload is ON by default: Klein-4B weights alone fill ~11 GB
    # in fp16, leaving no room for activations without layer-wise offloading.
    seq_offload = os.getenv("SEQUENTIAL_OFFLOAD", "1") == "1"

    logger.info("Initialising pipeline (model=%s, device=%s) …", model_id, device)
    _pipeline = FluxImg2Img(
        model_id=model_id,
        device=device,
        cpu_offload=cpu_offload,
        sequential_offload=seq_offload,
    )
    logger.info("Pipeline ready — server accepting requests.")
    yield
    # Cleanup (optional)
    del _pipeline


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Request / response schemas (JSON path)
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    prompt: str = Field(..., description="Text prompt that conditions the output.")
    image_b64: str = Field(..., description="Source image as a base64 string (data-URI or raw).")
    strength: float = Field(0.75, ge=0.0, le=1.0, description="How much to transform the source image.")
    # Klein sweet spot: 12–20 steps. Dev: 28. Schnell: ≤4.
    num_inference_steps: int = Field(20, ge=1, le=100)
    guidance_scale: float = Field(4.0, ge=0.0, le=20.0)
    seed: Optional[int] = Field(None, description="RNG seed for reproducibility.")
    # 512 is the safe max for 11 GB VRAM; 768 may work; 1024 will likely OOM.
    max_side: int = Field(512, ge=128, le=1024, description="Longest side of the (auto-scaled) output.")


class GenerateResponse(BaseModel):
    image_b64: str
    width: int
    height: int
    prompt: str
    strength: float
    seed: Optional[int]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "pipeline_loaded": _pipeline is not None}


@app.post("/generate", response_model=GenerateResponse)
async def generate_json(body: GenerateRequest):
    """
    Generate via JSON body with a base64-encoded source image.
    """
    if _pipeline is None:
        raise HTTPException(503, "Pipeline not ready.")

    try:
        src_image = base64_to_pil(body.image_b64)
    except Exception as exc:
        raise HTTPException(400, f"Could not decode image_b64: {exc}") from exc

    w, h = fit_dimensions(src_image.width, src_image.height, max_side=body.max_side)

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

    return GenerateResponse(
        image_b64=pil_to_base64(output),
        width=output.width,
        height=output.height,
        prompt=body.prompt,
        strength=body.strength,
        seed=body.seed,
    )


@app.post("/generate/upload", response_model=GenerateResponse)
async def generate_upload(
    file: UploadFile = File(..., description="Source image file."),
    prompt: str = Form(..., description="Text prompt."),
    strength: float = Form(0.75),
    num_inference_steps: int = Form(20),
    guidance_scale: float = Form(4.0),
    seed: Optional[int] = Form(None),
    max_side: int = Form(512),
):
    """
    Generate via multipart form upload — useful for direct browser / curl usage.
    """
    if _pipeline is None:
        raise HTTPException(503, "Pipeline not ready.")

    try:
        raw = await file.read()
        src_image = bytes_to_pil(raw)
    except Exception as exc:
        raise HTTPException(400, f"Could not read uploaded image: {exc}") from exc

    w, h = fit_dimensions(src_image.width, src_image.height, max_side=max_side)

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

    return GenerateResponse(
        image_b64=pil_to_base64(output),
        width=output.width,
        height=output.height,
        prompt=prompt,
        strength=strength,
        seed=seed,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    uvicorn.run(
        "server:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )
