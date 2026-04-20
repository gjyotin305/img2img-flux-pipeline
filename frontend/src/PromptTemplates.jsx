const TEMPLATES = [
  {
    style: 'Manga',
    tab: 'single',
    color: '#e879f9',
    glow: 'rgba(232,121,249,0.22)',
    icon: '漫',
    description: 'Japanese manga comic art',
    prompt:
      'Turn this into a shounen manga illustration rendered in bold black ink with expressive line weight variation, flat screen tone shading, and halftone dot patterns. Style: Japanese manga comic art. Mood: Dynamic, high-contrast, graphic.',
  },
  {
    style: 'Comic Strip',
    tab: 'single',
    color: '#f59e0b',
    glow: 'rgba(245,158,11,0.22)',
    icon: '💥',
    description: 'Classic superhero comic print',
    prompt:
      'Turn this into a classic superhero comic strip panel. Bold black ink outlines define every edge, flat Ben-Day dot printing fills colors in primary reds, yellows, and blues, harsh overhead lighting pops subjects from graphic halftone backgrounds with no gradients or soft shadows. Style: Golden age superhero comic print. Mood: Bold, energetic, graphic.',
  },
  {
    style: 'Noir',
    tab: 'single',
    color: '#94a3b8',
    glow: 'rgba(148,163,184,0.22)',
    icon: '◑',
    description: 'Cinematic 1940s noir',
    prompt:
      'Turn this into a 1940s cinematic film noir photograph. Harsh tungsten side lighting carves deep crushed blacks from stark highlights, venetian blind shadows stripe across surfaces, heavy 35mm grain desaturates every tone. Style: Classic film noir. Mood: Brooding, shadowy, tense.',
  },
  {
    style: 'Indie Film',
    tab: 'single',
    color: '#fb923c',
    glow: 'rgba(251,146,60,0.22)',
    icon: '▣',
    description: 'Artsy indie film look',
    prompt:
      'Turn this into a 16mm indie film still. Soft diffused natural window light falls flatly across the scene, Kodak 200T color cast drains warmth into muted earth tones, lifted shadows and organic grain texture throughout. Style: Artsy indie cinema. Mood: Melancholic, quiet, intimate.',
  },
  {
    style: 'Cyberpunk',
    tab: 'single',
    color: '#22d3ee',
    glow: 'rgba(34,211,238,0.22)',
    icon: '⬡',
    description: 'Neon-drenched dystopia',
    prompt:
      'Turn this into a cyberpunk scene. Neon pink and cyan rim lights bleed across rain-slicked reflective surfaces, anamorphic lens flares cut through dense atmospheric fog, deep blue-black shadows swallow everything beyond the glow. Style: Dystopian cyberpunk. Mood: Electric, dangerous, atmospheric.',
  },
  {
    style: '2000s Digicam',
    tab: 'single',
    color: '#fbbf24',
    glow: 'rgba(251,191,36,0.22)',
    icon: '⬛',
    description: 'Early 2000s digital camera',
    prompt:
      'Turn this into an early 2000s point-and-shoot digital photo. Built-in flash blows highlights flat, aggressive auto white balance oversaturates warm tones, low megapixel softness and JPEG compression artifacts texture every edge. Style: Early digicam snapshot. Mood: Casual, nostalgic, unpolished.',
  },
  {
    style: 'Oil Painting',
    tab: 'single',
    color: '#f97316',
    glow: 'rgba(249,115,22,0.22)',
    icon: '✦',
    description: 'Classical oil on canvas',
    prompt:
      'Turn this into a classical oil painting on canvas. Old masters Renaissance three-quarter lighting glazes luminous highlights over deep varnished amber shadows, rich impasto brushstrokes and visible canvas weave carry warm sienna and ochre tones throughout. Style: Old masters oil painting. Mood: Timeless, luminous, refined.',
  },
  {
    style: 'Watercolor',
    tab: 'single',
    color: '#60a5fa',
    glow: 'rgba(96,165,250,0.22)',
    icon: '◌',
    description: 'Soft watercolor illustration',
    prompt:
      'Turn this into a delicate watercolor illustration. Soft wet-on-wet washes bleed into cold-press paper grain, transparent pigment layers let white paper glow through, loose diffuse edges dissolve into subtle color pooling. Style: Fine art watercolor. Mood: Gentle, airy, hand-crafted.',
  },
  {
    style: 'Vaporwave',
    tab: 'single',
    color: '#a78bfa',
    glow: 'rgba(167,139,250,0.22)',
    icon: '▲',
    description: 'Retro 80s aesthetic',
    prompt:
      'Turn this into a vaporwave aesthetic image. Pastel purple and pink duotone gradients bathe every surface, magenta and cyan split toning shifts shadows cool and highlights warm, CRT scanlines and subtle glitch color fringing overlay the scene. Style: Retro vaporwave. Mood: Dreamy, nostalgic, surreal.',
  },
  {
    style: 'Film Grain',
    tab: 'single',
    color: '#d1c4a0',
    glow: 'rgba(209,196,160,0.22)',
    icon: '▦',
    description: 'Vintage analog film',
    prompt:
      'Turn this into an analog 35mm film photograph shot on Kodak Portra 400 at f/2.0. Heavy silver halide grain breathes through gently desaturated tones, warm lifted shadows, subtle lens vignette, and halation glow bleeding softly around light sources. Style: Analog film photography. Mood: Warm, timeless, intimate.',
  },
  {
    style: 'Pixel Art',
    tab: 'single',
    color: '#f472b6',
    glow: 'rgba(244,114,182,0.22)',
    icon: '⊞',
    description: 'Retro pixel game art',
    prompt:
      'Turn this into 16-bit SNES-era pixel art. Hard crisp pixel edges with no anti-aliasing, flat tile-based shading fills every block of color, limited dithered palette renders all tones, isometric sprite perspective throughout. Style: Retro pixel game art. Mood: Playful, nostalgic, graphic.',
  },
  {
    style: 'Modern Photorealism',
    tab: 'single',
    color: '#e2e8f0',
    glow: 'rgba(226,232,240,0.22)',
    icon: '◎',
    description: 'Contemporary high-fidelity photography',
    prompt:
      'Turn this into a contemporary photorealistic photograph shot on Sony A7IV with an 85mm lens at f/2.0. Natural light falls with accurate color rendition, tack-sharp focus resolves every detail with clean true-to-life color grading. Style: Modern editorial photography. Mood: Authentic, crisp, natural.',
  },
  {
    style: '80s Vintage Photo',
    tab: 'single',
    color: '#fb7185',
    glow: 'rgba(251,113,133,0.22)',
    icon: '▣',
    description: 'Warm faded 1980s film look',
    prompt:
      'Turn this into a 1980s vintage film photograph shot on Kodak Ektachrome. Warm yellowed shadow cast fades into muted desaturated midtones, coarse film grain softens edges, slightly overexposed highlights bloom with the glow of the era. Style: 1980s vintage film. Mood: Nostalgic, warm, faded.',
  },
  {
    style: 'Analogue Film',
    tab: 'single',
    color: '#a3a3a3',
    glow: 'rgba(163,163,163,0.22)',
    icon: '◫',
    description: '35mm analog film texture',
    prompt:
      'Turn this into a 35mm analogue film photograph shot on a 50mm lens at f/2.8. Practical warm overhead tungsten light sculpts Rembrandt shadows across surfaces, heavy organic grain and gentle desaturation carry a melancholic late-night atmosphere, soft background bokeh separates subject from scene. Style: Analogue 35mm film. Mood: Melancholic, moody, cinematic.',
  },
  {
    style: 'Vintage Cellphone',
    tab: 'single',
    color: '#86efac',
    glow: 'rgba(134,239,172,0.22)',
    icon: '▢',
    description: 'Early smartphone camera look',
    prompt:
      'Turn this into an early 2000s vintage cellphone camera photo. Poor indoor artificial light flattens everything, heavy JPEG compression artifacts roughen every surface, blurry soft focus and blown color noise collapse the narrow dynamic range into grainy dark shadows. Style: Vintage cellphone snapshot. Mood: Raw, lo-fi, candid.',
  },
  {
    style: 'Studio Portrait',
    tab: 'single',
    color: '#c084fc',
    glow: 'rgba(192,132,252,0.22)',
    icon: '◉',
    description: 'Professional studio portrait',
    prompt:
      'Turn this into a professional studio portrait photograph shot on Canon 5D Mark IV with an 85mm lens at f/1.8. A large softbox camera-left wraps soft, diffused light across the subject, a gentle fill light from the right lifts shadows without erasing depth, and a subtle hair light separates the subject cleanly from the neutral studio backdrop. Style: High-end studio portrait photography. Mood: Polished, intimate, timeless.',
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
