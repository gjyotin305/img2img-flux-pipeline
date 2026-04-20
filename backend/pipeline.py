"""
Flux Image-to-Image Pipeline with Text Prompt Conditioning.

Supports two backends selected automatically from the model_id:

  Flux2KleinPipeline  (FLUX.2-Klein-4B / 9B)
    The input image is used as a **reference conditioning** token — it is
    encoded by the VAE, concatenated with the noise latents, and attended to
    throughout denoising.  Generation always starts from pure noise, so there
    is no ``strength`` parameter.  Visual similarity to the source image is
    controlled indirectly by ``guidance_scale`` and the prompt.
    Recommended: num_inference_steps=20–50, guidance_scale=3.5–6.0.

  FluxImg2ImgPipeline  (FLUX.1-dev / FLUX.1-schnell)
    Traditional noise-injection img2img.  The source image is encoded,
    partially noised to ``strength`` level, then denoised.
    0.0 → output identical to input; 1.0 → full text-to-image from noise.
    Typical: strength=0.6–0.85, steps=28 (dev) / ≤4 (schnell).
"""

import logging
from typing import Optional, List

import torch
from diffusers import Flux2KleinPipeline, FluxImg2ImgPipeline
from PIL import Image

logger = logging.getLogger(__name__)

# GTX 1080Ti / any Pascal GPU has 11 GB VRAM.  At 512×512 with sequential
# offload the peak is ~7–8 GB; 768×768 pushes ~10 GB; 1024×1024 typically OOMs.
_MAX_SAFE_PIXELS_11GB = 768 * 768


class FluxImg2Img:
    """
    Unified wrapper around Flux2KleinPipeline and FluxImg2ImgPipeline.

    The correct diffusers class is selected automatically from ``model_id``:
    any model whose name contains "klein" → Flux2KleinPipeline, otherwise
    → FluxImg2ImgPipeline.

    Parameters
    ----------
    model_id:
        HuggingFace repo ID.
        Klein examples:
          "black-forest-labs/FLUX.2-klein-4B"
          "black-forest-labs/FLUX.2-klein-base-9B"
        Standard Flux examples:
          "black-forest-labs/FLUX.1-dev"
          "black-forest-labs/FLUX.1-schnell"
    device:
        Torch device string ("cuda", "cpu", "mps").
        Ignored when any offload mode is active.
    torch_dtype:
        Weight dtype.  float16 is required on Pascal (GTX 1080Ti); bfloat16
        on Ampere+ (RTX 3xxx/4xxx, A100, H100).
    cpu_offload:
        Move full model components to CPU between forward passes.
        Saves VRAM with a moderate speed penalty.  Mutually exclusive with
        sequential_offload (sequential_offload takes precedence if both set).
    sequential_offload:
        Offload individual sub-layers — lowest VRAM, slowest.
        Fits very constrained GPUs (~12 GB for the 12B model).
    enable_vae_tiling:
        Tile the VAE decode pass to reduce peak VRAM for large images.
    """

    def __init__(
        self,
        model_id: str = "black-forest-labs/FLUX.2-klein-4B",
        device: str = "cuda",
        # float16 is required on Pascal (GTX 1080Ti / sm_61).
        # bfloat16 has no native CUDA kernels on Pascal — PyTorch silently
        # upcasts to float32 for compute, wasting VRAM and throughput.
        torch_dtype: torch.dtype = torch.float16,
        cpu_offload: bool = False,
        sequential_offload: bool = False,
        enable_vae_tiling: bool = True,
    ) -> None:
        self.model_id = model_id
        self.device = device
        self.torch_dtype = torch_dtype
        self._is_klein = "klein" in model_id.lower()
        self._is_schnell = "schnell" in model_id.lower()
        self._offloaded = cpu_offload or sequential_offload

        if torch_dtype == torch.bfloat16:
            logger.warning(
                "bfloat16 requested but GTX 1080Ti (Pascal/sm_61) has no native "
                "bf16 CUDA kernels. Ops will upcast to float32, increasing VRAM "
                "usage and reducing throughput. Use torch.float16 instead."
            )

        PipelineClass = Flux2KleinPipeline if self._is_klein else FluxImg2ImgPipeline
        logger.info("Loading %s from %s …", PipelineClass.__name__, model_id)

        self.pipe = PipelineClass.from_pretrained(model_id, torch_dtype=torch_dtype)

        if sequential_offload:
            self.pipe.enable_sequential_cpu_offload()
            logger.info("Sequential CPU offload enabled.")
        elif cpu_offload:
            self.pipe.enable_model_cpu_offload()
            logger.info("Model CPU offload enabled.")
        else:
            self.pipe = self.pipe.to(device)

        if enable_vae_tiling:
            self.pipe.vae.enable_tiling()
            logger.info("VAE tiling enabled.")

        try:
            self.pipe.enable_xformers_memory_efficient_attention()
            logger.info("xformers memory-efficient attention enabled.")
        except ModuleNotFoundError:
            self.pipe.enable_attention_slicing(slice_size="auto")
            logger.info("xformers not found; attention slicing enabled as fallback.")

        logger.info("Pipeline ready.")

    def generate(
        self,
        prompt: str,
        image: Image.Image,
        strength: float = 0.75,
        num_inference_steps: int = 20,
        guidance_scale: float = 3.5,
        seed: Optional[int] = None,
        target_width: Optional[int] = None,
        target_height: Optional[int] = None,
    ) -> Image.Image:
        image = self._preprocess(image, target_width, target_height)

        pixels = image.width * image.height
        if pixels > _MAX_SAFE_PIXELS_11GB:
            logger.warning(
                "Image resolution %dx%d (%d px) exceeds the recommended limit "
                "for 11 GB VRAM (%d px ≈ 768×768). This may OOM. "
                "Pass target_width=512, target_height=512 to be safe.",
                image.width, image.height, pixels, _MAX_SAFE_PIXELS_11GB,
            )

        # When any offload mode is active, the model lives on CPU between
        # steps, so the generator must also live on CPU.
        generator_device = "cpu" if self._offloaded else self.device
        generator = (
            torch.Generator(device=generator_device).manual_seed(seed)
            if seed is not None
            else None
        )

        if self._is_klein:
            result = self._run_klein(prompt, image, num_inference_steps, guidance_scale, generator)
        else:
            result = self._run_standard(prompt, image, strength, num_inference_steps, guidance_scale, generator)

        return result.images[0]
    
    def generate_multi_image(
        self,
        prompt: str,
        images: List[Image.Image],
        num_inference_steps: int = 20,
        guidance_scale: float = 3.5,
        seed: Optional[int] = None,
        target_width: Optional[int] = None,
        target_height: Optional[int] = None,
    ) -> Image.Image:
        """
        Generate from multiple reference images.  Klein-only: Flux2KleinPipeline
        accepts a list of VAE-encoded reference tokens, so all images in the list
        attend jointly to the output at every denoising step.

        Not supported for FluxImg2ImgPipeline (dev / schnell) — those pipelines
        only accept a single conditioning image.
        """
        if not self._is_klein:
            raise NotImplementedError(
                "generate_multi_image is only supported for Klein models "
                "(Flux2KleinPipeline).  Use generate() for FLUX.1-dev / schnell."
            )

        if not images:
            raise ValueError("images list must not be empty.")

        processed = [self._preprocess(img, target_width, target_height) for img in images]

        # Use first image dimensions for output size and VRAM check.
        ref = processed[0]
        pixels = ref.width * ref.height
        if pixels > _MAX_SAFE_PIXELS_11GB:
            logger.warning(
                "Image resolution %dx%d (%d px) exceeds the recommended limit "
                "for 11 GB VRAM (%d px ≈ 768×768). This may OOM. "
                "Pass target_width=512, target_height=512 to be safe.",
                ref.width, ref.height, pixels, _MAX_SAFE_PIXELS_11GB,
            )

        generator_device = "cpu" if self._offloaded else self.device
        generator = (
            torch.Generator(device=generator_device).manual_seed(seed)
            if seed is not None
            else None
        )

        result = self._run_klein_multi(prompt, processed, num_inference_steps, guidance_scale, generator)
        return result.images[0]

    def _run_klein(
        self,
        prompt: str,
        image: Image.Image,
        num_inference_steps: int,
        guidance_scale: float,
        generator: Optional[torch.Generator],
    ):
        """
        Flux2KleinPipeline call.

        The source image is encoded by the VAE into latent tokens that are
        concatenated with the noised output tokens.  The transformer attends
        jointly to both sets of tokens at every denoising step, so the
        reference image's structure and style influence the output without
        the hard noise-injection of strength-based img2img.
        """
        logger.info(
            "Klein generate | prompt=%r | steps=%d | cfg=%.1f | size=%dx%d",
            prompt[:80], num_inference_steps, guidance_scale,
            image.width, image.height,
        )
        return self.pipe(
            prompt=prompt,
            image=[image],          # list of PIL reference images
            height=image.height,
            width=image.width,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator,
        )

    def _run_klein_multi(
        self,
        prompt: str,
        images: List[Image.Image],
        num_inference_steps: int,
        guidance_scale: float,
        generator: Optional[torch.Generator],
    ):
        """
        Flux2KleinPipeline call with multiple reference images.

        All images are VAE-encoded and their latent tokens are concatenated with
        the noised output tokens.  The transformer cross-attends to every
        reference simultaneously, blending structure and style from all inputs.
        """
        ref = images[0]
        logger.info(
            "Klein multi-image generate | prompt=%r | n_refs=%d | steps=%d | cfg=%.1f | size=%dx%d",
            prompt[:80], len(images), num_inference_steps, guidance_scale,
            ref.width, ref.height,
        )
        return self.pipe(
            prompt=prompt,
            image=images,
            height=ref.height,
            width=ref.width,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator,
        )

    def _run_standard(
        self,
        prompt: str,
        image: Image.Image,
        strength: float,
        num_inference_steps: int,
        guidance_scale: float,
        generator: Optional[torch.Generator],
    ):
        """
        FluxImg2ImgPipeline call (FLUX.1-dev / FLUX.1-schnell).

        Schnell is a step-distilled model: guidance_scale must be 0 and
        num_inference_steps capped at 4 for best results.
        """
        if self._is_schnell:
            guidance_scale = 0.0
            num_inference_steps = min(num_inference_steps, 4)

        logger.info(
            "Standard generate | prompt=%r | strength=%.2f | steps=%d | cfg=%.1f",
            prompt[:80], strength, num_inference_steps, guidance_scale,
        )
        return self.pipe(
            prompt=prompt,
            image=image,
            strength=strength,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            generator=generator,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _preprocess(
        image: Image.Image,
        width: Optional[int],
        height: Optional[int],
    ) -> Image.Image:
        """Convert to RGB and optionally resize to (width, height)."""
        image = image.convert("RGB")
        if width and height:
            image = image.resize((width, height), Image.LANCZOS)
        elif width or height:
            w, h = image.size
            if width:
                height = int(h * width / w)
            else:
                width = int(w * height / h)
            image = image.resize((width, height), Image.LANCZOS)
        return image


# if __name__ == "__main__":
#     import pathlib

#     # ------------------------------------------------------------------ #
#     # Sample inference — run from the backend/ directory:                 #
#     #   python pipeline.py                                                #
#     # ------------------------------------------------------------------ #

#     INPUT_IMAGE  = pathlib.Path(__file__).parent / "hinata.png"
#     OUTPUT_IMAGE = pathlib.Path(__file__).parent / "hinata_output.png"

#     PROMPT = """
#     Take the woman in the image, keep identical pose, eye color, framing, camera angle, hairstyle, hair color, skin tone, and expression,
#     transform into a stunning ultra high-resolution hyper-realistic portrait photograph.
#     Create a beautiful, natural, lifelike appearance with smooth skin texture, detailed eyes with natural reflections, and individual hair strands.
#     Use professional full-frame DSLR look, shallow depth of field, crisp focus, and high dynamic range.
#     """
#     # Klein does not use strength; dev/schnell does.
#     NUM_INFERENCE_STEPS = 50
#     GUIDANCE_SCALE      = 3.5
#     SEED                = 42

#     logging.basicConfig(level=logging.INFO)

#     src = Image.open(INPUT_IMAGE)
#     print(f"Loaded source image: {src.size[0]}×{src.size[1]}  ({INPUT_IMAGE.name})")

#     pipe = FluxImg2Img(
#         model_id="black-forest-labs/FLUX.2-klein-base-4B",
#     )

#     output = pipe.generate(
#         prompt=PROMPT,
#         image=src,
#         num_inference_steps=NUM_INFERENCE_STEPS,
#         guidance_scale=GUIDANCE_SCALE,
#         seed=SEED,
#         target_width=1024,
#         target_height=1024,
#     )

#     output.save(OUTPUT_IMAGE)
#     print(f"Saved output image → {OUTPUT_IMAGE}")
