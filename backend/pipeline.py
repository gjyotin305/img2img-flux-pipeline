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
    def __init__(
        self,
        model_id: str = "black-forest-labs/FLUX.2-klein-4B",
        device: str = "cuda",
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
