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
from typing import Optional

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
            # Slowest; offloads sub-layers one at a time — minimal VRAM.
            # Required on 11 GB for Klein-4B (weights alone: ~11 GB in fp16).
            self.pipe.enable_sequential_cpu_offload()
            logger.info("Sequential CPU offload enabled.")
        elif cpu_offload:
            # Moderate; offloads whole components (text_encoder, transformer, vae).
            # May still OOM on 11 GB for Klein-4B — prefer sequential_offload.
            self.pipe.enable_model_cpu_offload()
            logger.info("Model CPU offload enabled.")
        else:
            self.pipe = self.pipe.to(device)

        if enable_vae_tiling:
            self.pipe.vae.enable_tiling()
            logger.info("VAE tiling enabled.")

        # Memory-efficient attention: xformers works on Pascal (sm_61) unlike
        # Flash Attention which requires Ampere (sm_80+).
        try:
            self.pipe.enable_xformers_memory_efficient_attention()
            logger.info("xformers memory-efficient attention enabled.")
        except ModuleNotFoundError:
            # xformers not installed — fall back to PyTorch attention slicing.
            # This reduces peak VRAM at the cost of a small speed penalty.
            self.pipe.enable_attention_slicing(slice_size="auto")
            logger.info("xformers not found; attention slicing enabled as fallback.")

        logger.info("Pipeline ready.")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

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
        """
        Run text-conditioned image generation.

        Parameters
        ----------
        prompt:
            Text description that steers the output.
        image:
            Source PIL image.  Resized if target_width / target_height given.
        strength:
            **Klein models only — ignored for Klein.**
            For standard Flux (dev / schnell): 0.0 → keep input unchanged,
            1.0 → full text-to-image from noise. Typical range: 0.5–0.85.
        num_inference_steps:
            Total denoising steps.
            Klein default: 20.  Dev default: 28.  Schnell: ≤4.
        guidance_scale:
            Classifier-free guidance weight.
            Klein / Dev typical: 3.5–6.0.
            Schnell: forced to 0.0 (distilled model ignores guidance).
        seed:
            Optional RNG seed for reproducibility.
        target_width / target_height:
            Resize the input before passing to the pipeline.  FLUX works
            best with multiples of 16; 512, 768, 1024 are common.
            For Klein, the output resolution matches the (resized) input.

        Returns
        -------
        PIL.Image
            Generated output image.
        """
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

    # ------------------------------------------------------------------
    # Internal dispatch
    # ------------------------------------------------------------------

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


if __name__ == "__main__":
    import pathlib

    # ------------------------------------------------------------------ #
    # Sample inference — run from the backend/ directory:                 #
    #   python pipeline.py                                                #
    # ------------------------------------------------------------------ #

    INPUT_IMAGE  = pathlib.Path(__file__).parent / "hinata.png"
    OUTPUT_IMAGE = pathlib.Path(__file__).parent / "hinata_output.png"

    # PROMPT = """ 
    # Keep the original subject, pose, framing, and composition exactly as in the input image.
    # Transform the visual style into a high-quality anime illustration with clean line art, expressive anime eyes, simplified yet refined facial features, and soft cel shading.
    # Apply a warm color palette with dominant golden, amber, and soft orange tones. Introduce gentle cinematic lighting with warm highlights and subtle glow, creating a cozy and emotional atmosphere.
    # Ensure smooth gradients, polished rendering, and stylized anime textures while maintaining realistic proportions and identity consistency.
    # Match lighting, shadows, and color harmony to the new anime style for a cohesive final image.
    # """
    # PROMPT = """
    # Keep the original subject, pose, and composition exactly as in the input image.
    # Transform the scene into a futuristic cyberpunk anime setting, where the subject exists in a dense neon-lit cityscape filled with holographic signs, digital billboards, and glowing infrastructure.
    # Surfaces reflect vibrant neon colors, with wet streets, glass panels, and metallic elements adding depth and texture. The character is rendered in a sharp anime style with clean line art, expressive eyes, and refined cel shading, enhanced with subtle futuristic detailing.
    # Lighting is dominated by intense neon sources—electric blue, magenta, and violet—casting dramatic rim light and reflections across the subject and environment. Soft volumetric fog diffuses the light, creating depth and atmosphere.
    # The overall mood is cinematic, high-tech, and slightly dystopian, with a sense of immersion and visual intensity, while maintaining identity consistency and anatomical accuracy.
    # """
    # PROMPT = """
    # Keep the original object, shape, and composition exactly as in the input image.
    # Transform the object into a highly realistic, photorealistic version with accurate materials, natural surface textures, and physically plausible details. Surfaces should show subtle imperfections such as micro-scratches, roughness, and real-world wear.
    # Render the object with true-to-life materials such as metal, glass, plastic, or fabric depending on its form, with realistic reflections, refractions, and light interaction.
    # Illuminate the scene with natural, soft diffused lighting, as if photographed in a real environment, with gentle shadows and accurate color tones. Light should interact naturally with the object, creating depth, highlights, and realistic contrast.
    # The final result should resemble a high-resolution professional product photograph, with clean composition, realistic depth of field, and authentic visual fidelity.
    # """
    PROMPT = """
    The woman in the image, preserve exact identity and facial structure, transform into a stunning ultra high-resolution hyper-realistic portrait photograph.
    Create a beautiful, natural, lifelike appearance with flawless yet realistic skin texture, fine pores, subtle imperfections, detailed eyes with natural reflections, and individual hair strands.
    Apply cinematic soft lighting, gentle highlights, and realistic shadows for depth and dimension.
    Use professional full-frame DSLR look, shallow depth of field, crisp focus, and high dynamic range.
    Keep identical pose, eye color, framing, camera angle, hairstyle, hair color, skin tone, and expression.
    Background softly blurred with natural bokeh, consistent with original scene.
    No stylization, no painting effects — strictly photorealistic enhancement only.
    """

    # Klein does not use strength; dev/schnell does.
    NUM_INFERENCE_STEPS = 50
    GUIDANCE_SCALE      = 1.0
    SEED                = 42

    logging.basicConfig(level=logging.INFO)

    src = Image.open(INPUT_IMAGE)
    print(f"Loaded source image: {src.size[0]}×{src.size[1]}  ({INPUT_IMAGE.name})")

    pipe = FluxImg2Img(
        model_id="black-forest-labs/FLUX.2-klein-base-4B",
        cpu_offload=True,
        enable_vae_tiling=True,
    )

    output = pipe.generate(
        prompt=PROMPT,
        image=src,
        num_inference_steps=NUM_INFERENCE_STEPS,
        guidance_scale=GUIDANCE_SCALE,
        seed=SEED,
        target_width=512,
        target_height=512,
    )

    output.save(OUTPUT_IMAGE)
    print(f"Saved output image → {OUTPUT_IMAGE}")
