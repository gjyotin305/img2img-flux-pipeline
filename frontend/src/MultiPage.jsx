import { useState, useRef, useCallback } from 'react'

const SAMPLES = [
  { name: 'Old',    file: '/samples/old.jpg' },
  { name: 'Dog',     file: '/samples/dog.png' },
  { name: 'Naruto',  file: '/samples/naruto.jpg' },
  { name: 'Sunset', file: '/samples/scenic.jpg' },
  { name: 'Cat', file: '/samples/cat_bday.jpg' },
  { name: 'Event', file: '/samples/event.jpg' },
]

export default function MultiPage({ prompt, setPrompt }) {
  const [files,        setFiles]        = useState([])
  const [previews,     setPreviews]     = useState([])
  const [outputImage,  setOutputImage]  = useState(null)
  const [isLoading,    setIsLoading]    = useState(false)
  const [error,        setError]        = useState(null)
  const [isDragging,   setIsDragging]   = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)

  const [numSteps,      setNumSteps]      = useState(20)
  const [guidanceScale, setGuidanceScale] = useState(4.0)
  const [seed,          setSeed]          = useState('')
  const [width,         setWidth]         = useState(512)
  const [height,        setHeight]        = useState(512)

  const fileInputRef = useRef(null)

  const MAX_IMAGES = 2

  const addFiles = useCallback((incoming) => {
    const imageFiles = Array.from(incoming).filter(f => f.type.startsWith('image/'))
    if (!imageFiles.length) return

    const slots = MAX_IMAGES - files.length
    if (slots <= 0) return

    imageFiles.slice(0, slots).forEach(file => {
      const reader = new FileReader()
      reader.onload = (e) => {
        setFiles(prev => [...prev, file])
        setPreviews(prev => [...prev, e.target.result])
      }
      reader.readAsDataURL(file)
    })
    setOutputImage(null)
    setError(null)
  }, [files])

  const removeImage = useCallback((idx) => {
    setFiles(prev => prev.filter((_, i) => i !== idx))
    setPreviews(prev => prev.filter((_, i) => i !== idx))
  }, [])

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setIsDragging(false)
    addFiles(e.dataTransfer.files)
  }, [addFiles])

  const handlePanelDragLeave = useCallback((e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) setIsDragging(false)
  }, [])

  const handleSample = useCallback(async (sample) => {
    try {
      const res  = await fetch(sample.file)
      const blob = await res.blob()
      addFiles([new File([blob], `${sample.name.toLowerCase()}.png`, { type: 'image/png' })])
    } catch {
      setError('Failed to load sample image.')
    }
  }, [addFiles])

  const handleGenerate = useCallback(async () => {
    if (!files.length || !prompt.trim()) return
    setIsLoading(true)
    setError(null)

    const form = new FormData()
    files.forEach(f => form.append('files', f))
    form.append('prompt',              prompt)
    form.append('num_inference_steps', numSteps)
    form.append('guidance_scale',      guidanceScale)
    form.append('width',               width)
    form.append('height',              height)
    if (seed !== '') form.append('seed', parseInt(seed, 10))

    try {
      const res = await fetch('/generate/multi/upload', { method: 'POST', body: form })
      if (!res.ok) {
        let msg = `Server error ${res.status}`
        try { msg = (await res.json()).detail } catch {}
        throw new Error(msg)
      }
      const blob = await res.blob()
      setOutputImage(prev => { if (prev) URL.revokeObjectURL(prev); return URL.createObjectURL(blob) })
    } catch (e) {
      setError(e.message)
    } finally {
      setIsLoading(false)
    }
  }, [files, prompt, numSteps, guidanceScale, seed, width, height])

  const handleDownload = useCallback(() => {
    if (!outputImage) return
    const a = document.createElement('a')
    a.href = outputImage
    a.download = `flux-multi-${Date.now()}.png`
    a.click()
  }, [outputImage])

  const canGenerate = files.length > 0 && prompt.trim().length > 0 && !isLoading

  return (
    <>
      <main className="workspace">
        {/* Reference images panel */}
        <section
          className="panel"
          onDragEnter={(e) => { e.preventDefault(); setIsDragging(true) }}
          onDragOver={(e)  => { e.preventDefault(); setIsDragging(true) }}
          onDragLeave={handlePanelDragLeave}
          onDrop={handleDrop}
        >
          <p className="panel__label">
            REFERENCE IMAGES <span className="panel__limit">{files.length} / {MAX_IMAGES}</span>
          </p>

          <div className={`ref-grid ${isDragging ? 'ref-grid--over' : ''}`}>
            {previews.map((src, i) => (
              <div key={i} className="ref-thumb">
                <img src={src} alt={`Reference ${i + 1}`} />
                <button
                  className="ref-thumb__remove"
                  onClick={() => removeImage(i)}
                  aria-label={`Remove image ${i + 1}`}
                >
                  <svg viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M2 2l8 8M10 2L2 10" strokeLinecap="round" />
                  </svg>
                </button>
                <span className="ref-thumb__idx">{i + 1}</span>
              </div>
            ))}

            {files.length < MAX_IMAGES && (
              <button className="ref-add" onClick={() => fileInputRef.current?.click()}>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M12 5v14M5 12h14" strokeLinecap="round" />
                </svg>
                <span>Add</span>
              </button>
            )}
          </div>

          {previews.length === 0 && (
            <p className="ref-hint">
              Drop up to {MAX_IMAGES} images here or click Add — all references attend jointly during denoising (Klein models only)
            </p>
          )}

          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            multiple
            style={{ display: 'none' }}
            onChange={(e) => addFiles(e.target.files)}
          />

          <p className="panel__label panel__label--sm">SAMPLES</p>
          <div className="samples">
            {SAMPLES.map((s) => (
              <button
                key={s.name}
                className="sample"
                onClick={() => handleSample(s)}
                title={s.name}
                disabled={files.length >= MAX_IMAGES}
              >
                <img src={s.file} alt={s.name} />
                <span>{s.name}</span>
              </button>
            ))}
          </div>
        </section>

        {/* Output panel */}
        <section className="panel panel--output">
          <p className="panel__label">OUTPUT</p>

          <div className="outputzone">
            {isLoading ? (
              <div className="outputzone__loading">
                <span className="ring" />
                <span className="outputzone__loading-text">Generating…</span>
              </div>
            ) : outputImage ? (
              <>
                <img src={outputImage} alt="Generated output" className="dropzone__img" />
                <button className="outputzone__download" onClick={handleDownload}>
                  <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
                    <path d="M8 2v8M5 7l3 3 3-3" strokeLinecap="round" strokeLinejoin="round"/>
                    <path d="M3 13h10" strokeLinecap="round"/>
                  </svg>
                  Download
                </button>
              </>
            ) : (
              <div className="outputzone__empty">
                <div className="outputzone__grid" aria-hidden />
                <span className="outputzone__empty-text">Output will appear here</span>
              </div>
            )}
          </div>
        </section>
      </main>

      {/* Controls */}
      <div className="controls">
        {error && <div className="error-bar">{error}</div>}

        <div className="prompt-row">
          <textarea
            className="prompt"
            placeholder="Describe the transformation…"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={2}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) handleGenerate() }}
          />
          <button
            className={`gen-btn ${isLoading ? 'gen-btn--busy' : ''}`}
            disabled={!canGenerate}
            onClick={handleGenerate}
          >
            {isLoading
              ? <><span className="gen-btn__spinner" />Generating</>
              : 'Generate'}
          </button>
        </div>

        <button className="adv-toggle" onClick={() => setShowAdvanced(v => !v)}>
          <span>Advanced</span>
          <svg
            className={`adv-toggle__chevron ${showAdvanced ? 'adv-toggle__chevron--open' : ''}`}
            viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2"
          >
            <path d="M6 4l4 4-4 4" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </button>

        {showAdvanced && (
          <div className="adv-panel">
            <div className="adv-grid">
              <label className="adv-field">
                <span className="adv-field__name">Inference Steps <em>{numSteps}</em></span>
                <input type="range" min="1" max="100" step="1" value={numSteps}
                  onChange={(e) => setNumSteps(parseInt(e.target.value))} />
              </label>

              <label className="adv-field">
                <span className="adv-field__name">Guidance Scale <em>{guidanceScale.toFixed(1)}</em></span>
                <input type="range" min="0" max="20" step="0.5" value={guidanceScale}
                  onChange={(e) => setGuidanceScale(parseFloat(e.target.value))} />
              </label>

              <label className="adv-field">
                <span className="adv-field__name">Width <em>{width}px</em></span>
                <input type="range" min="128" max="1024" step="64" value={width}
                  onChange={(e) => setWidth(parseInt(e.target.value))} />
              </label>

              <label className="adv-field">
                <span className="adv-field__name">Height <em>{height}px</em></span>
                <input type="range" min="128" max="1024" step="64" value={height}
                  onChange={(e) => setHeight(parseInt(e.target.value))} />
              </label>

              <label className="adv-field">
                <span className="adv-field__name">Seed <em>optional</em></span>
                <input
                  type="number"
                  className="adv-field__number"
                  placeholder="random"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                />
              </label>
            </div>
          </div>
        )}
      </div>
    </>
  )
}
