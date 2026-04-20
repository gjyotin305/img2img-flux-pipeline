const TEMPLATES = [
  {
    style: 'Manga',
    tab: 'single',
    color: '#e879f9',
    glow: 'rgba(232,121,249,0.22)',
    icon: '漫',
    description: 'Japanese manga comic art',
    prompt:
      'Convert Style to shounen manga illustration, bold black ink line art, high-contrast screen tone shading, dramatic perspective lines, halftone dot patterns, flat black and white rendering, expressive ink weight variation, sharp clean outlines',
  },
  {
    style: 'Noir',
    tab: 'single',
    color: '#94a3b8',
    glow: 'rgba(148,163,184,0.22)',
    icon: '◑',
    description: 'Cinematic 1940s noir',
    prompt:
      'Convert Style to 1940s cinematic film noir, dramatic chiaroscuro lighting, deep crushed blacks, venetian blind shadow patterns, grainy monochrome desaturation, stark high-contrast tones, practical tungsten light sources, moody rain-soaked atmosphere, 35mm film grain',
  },
  {
    style: 'Indie Film',
    tab: 'single',
    color: '#fb923c',
    glow: 'rgba(251,146,60,0.22)',
    icon: '▣',
    description: 'Artsy indie film look',
    prompt:
      'Convert Style to 16mm indie film aesthetic, Kodak 200T color cast, desaturated muted earth tones, soft natural window light, shallow depth of field, organic film grain, lifted shadows, slightly underexposed midtones, melancholic quiet mood',
  },
  {
    style: 'Cyberpunk',
    tab: 'single',
    color: '#22d3ee',
    glow: 'rgba(34,211,238,0.22)',
    icon: '⬡',
    description: 'Neon-drenched dystopia',
    prompt:
      'Convert Style to cyberpunk aesthetic, neon pink and cyan rim lighting, rain-slicked reflective surfaces, holographic color overlays, anamorphic lens flares, dense atmospheric fog, deep blue-black shadows, high-contrast neon color grading, blade runner visual tone',
  },
  {
    style: '4K Upscale',
    tab: 'single',
    color: '#34d399',
    glow: 'rgba(52,211,153,0.22)',
    icon: '◈',
    description: 'Ultra-sharp enhanced detail',
    prompt:
      'Convert Style to ultra-sharp 4K photorealistic quality, crystal-clear fine micro-textures, high dynamic range tonal range, pristine focus across all surfaces, professional studio lighting, clean neutral color grading, maximum detail resolution, shot on Hasselblad X2D',
  },
  {
    style: '2000s Digicam',
    tab: 'single',
    color: '#fbbf24',
    glow: 'rgba(251,191,36,0.22)',
    icon: '⬛',
    description: 'Early 2000s digital camera',
    prompt:
      'Convert Style to early 2000s point-and-shoot digital aesthetic, oversaturated warm color cast, blown highlights from built-in flash, low megapixel softness, visible JPEG compression artifacts, hot pixel noise, aggressive auto white balance, casual snapshot framing',
  },
  {
    style: 'Oil Painting',
    tab: 'single',
    color: '#f97316',
    glow: 'rgba(249,115,22,0.22)',
    icon: '✦',
    description: 'Classical oil on canvas',
    prompt:
      'Convert Style to classical oil painting on canvas, rich impasto brushstroke texture, old masters Renaissance lighting, deep varnished amber shadows, glazed luminous highlights, warm sienna and ochre palette, visible canvas weave, painterly color transitions',
  },
  {
    style: 'Watercolor',
    tab: 'single',
    color: '#60a5fa',
    glow: 'rgba(96,165,250,0.22)',
    icon: '◌',
    description: 'Soft watercolor illustration',
    prompt:
      'Convert Style to delicate watercolor illustration, soft wet-on-wet bleeding washes, textured cold-press paper grain, transparent layered pigment, white paper showing through, pastel desaturated tones, loose diffuse edges, subtle color pooling at wash boundaries',
  },
  {
    style: 'Vaporwave',
    tab: 'single',
    color: '#a78bfa',
    glow: 'rgba(167,139,250,0.22)',
    icon: '▲',
    description: 'Retro 80s aesthetic',
    prompt:
      'Convert Style to vaporwave aesthetic, pastel purple and pink duotone gradient, chrome reflective surfaces, retro 80s synth color grading, CRT scanline overlay, subtle glitch color shifting, soft magenta and cyan split toning, warm analog signal degradation',
  },
  {
    style: 'Ghibli',
    tab: 'single',
    color: '#4ade80',
    glow: 'rgba(74,222,128,0.22)',
    icon: '⊕',
    description: 'Studio Ghibli animation',
    prompt:
      'Convert Style to Studio Ghibli hand-drawn animation aesthetic, soft painterly watercolor backgrounds, warm golden natural light, cel-shaded rendering with clean outlines, rich saturated greens and blues, whimsical gentle color palette, visible brushwork in backgrounds',
  },
  {
    style: 'Film Grain',
    tab: 'single',
    color: '#d1c4a0',
    glow: 'rgba(209,196,160,0.22)',
    icon: '▦',
    description: 'Vintage analog film',
    prompt:
      'Convert Style to analog 35mm film, shot on Kodak Portra 400, heavy organic silver halide grain, warm lifted shadows, subtle lens vignette, halation glow around highlights, slightly faded exposure, gentle color desaturation, soft highlight roll-off, f/2.0 shallow depth',
  },
  {
    style: 'Pixel Art',
    tab: 'single',
    color: '#f472b6',
    glow: 'rgba(244,114,182,0.22)',
    icon: '⊞',
    description: 'Retro pixel game art',
    prompt:
      'Convert Style to 16-bit SNES-era pixel art, hard crisp pixel edges, limited dithered color palette, isometric sprite rendering, flat tile-based shading, retro game visual style, blocky color fills with no anti-aliasing',
  },
]

const TAB_LABEL = { single: 'Img2Img', multi: 'Multi-Reference' }
const TAB_COLOR = { single: 'var(--cyan)', multi: 'var(--accent)' }

export default function PromptTemplates({ onSelect }) {
  return (
    <div className="pt-page">
      <div className="pt-header">
        <p className="pt-title">Style Templates</p>
        <p className="pt-sub">Click any template to load its prompt and jump to the right tab</p>
      </div>
      <div className="pt-grid">
        {TEMPLATES.map((t) => (
          <button
            key={t.style}
            className="pt-card"
            style={{ '--card-color': t.color, '--card-glow': t.glow }}
            onClick={() => onSelect(t.prompt, t.tab)}
          >
            <div className="pt-card__top">
              <span className="pt-card__icon">{t.icon}</span>
              <span
                className="pt-card__tab-badge"
                style={{ color: TAB_COLOR[t.tab], borderColor: TAB_COLOR[t.tab] }}
              >
                {TAB_LABEL[t.tab]}
              </span>
            </div>
            <span className="pt-card__style">{t.style}</span>
            <span className="pt-card__desc">{t.description}</span>
            <p className="pt-card__prompt">{t.prompt}</p>
            <span className="pt-card__cta">Use Prompt →</span>
          </button>
        ))}
      </div>
    </div>
  )
}
