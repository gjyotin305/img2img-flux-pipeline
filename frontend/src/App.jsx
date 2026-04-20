import { useState, useRef, useCallback, useEffect } from 'react'
import './App.css'
import AuthPage from './AuthPage'
import PromptTemplates from './PromptTemplates'

const SAMPLES = [
  { name: 'Old',    file: '/samples/old.jpg' },
  { name: 'Dog',     file: '/samples/dog.png' },
  { name: 'Naruto',  file: '/samples/naruto.jpg' },
  { name: 'Sunset', file: '/samples/scenic.jpg' },
  { name: 'Cat', file: '/samples/cat_bday.jpg' },
  { name: 'Event', file: '/samples/event.jpg' },
]

export default function App() {
  const [inputFile,    setInputFile]    = useState(null)
  const [inputPreview, setInputPreview] = useState(null)
  const [outputImage,  setOutputImage]  = useState(null)
  const [prompt,       setPrompt]       = useState('')
  const [isLoading,    setIsLoading]    = useState(false)
  const [error,        setError]        = useState(null)
  const [isDragging,   setIsDragging]   = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [serverStatus, setServerStatus] = useState('checking')

  const [strength,      setStrength]      = useState(0.75)
  const [numSteps,      setNumSteps]      = useState(20)
  const [guidanceScale, setGuidanceScale] = useState(4.0)
  const [seed,          setSeed]          = useState('')
  const [width,         setWidth]         = useState(512)
  const [height,        setHeight]        = useState(512)

  const [page, setPage] = useState('single')

  const [user,  setUser]  = useState(() => localStorage.getItem('flux_user') || null)
  const [token, setToken] = useState(() => localStorage.getItem('flux_token') || null)

  const handleAuth = useCallback((username, tok) => {
    localStorage.setItem('flux_user', username)
    localStorage.setItem('flux_token', tok)
    setUser(username)
    setToken(tok)
  }, [])

  const handleLogout = useCallback(async () => {
    const tok = localStorage.getItem('flux_token')
    if (tok) await fetch('/auth/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: tok }) }).catch(() => {})
    localStorage.removeItem('flux_user')
    localStorage.removeItem('flux_token')
    setUser(null)
    setToken(null)
  }, [])

  const fileInputRef = useRef(null)

  useEffect(() => {
    fetch('/health')
      .then(r => r.json())
      .then(d => setServerStatus(d.pipeline_loaded ? 'online' : 'loading'))
      .catch(() => setServerStatus('offline'))
  }, [])

  const applyFile = useCallback((file) => {
    if (!file || !file.type.startsWith('image/')) return
    setInputFile(file)
    const reader = new FileReader()
    reader.onload = (e) => setInputPreview(e.target.result)
    reader.readAsDataURL(file)
    setOutputImage(null)
    setError(null)
  }, [])

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    setIsDragging(false)
    applyFile(e.dataTransfer.files[0])
  }, [applyFile])

  const handleSample = useCallback(async (sample) => {
    try {
      const res  = await fetch(sample.file)
      const blob = await res.blob()
      applyFile(new File([blob], `${sample.name.toLowerCase()}.png`, { type: 'image/png' }))
    } catch {
      setError('Failed to load sample image.')
    }
  }, [applyFile])

  const handleGenerate = useCallback(async () => {
    if (!inputFile || !prompt.trim()) return
    setIsLoading(true)
    setError(null)

    const form = new FormData()
    form.append('file',                inputFile)
    form.append('prompt',              prompt)
    form.append('strength',            strength)
    form.append('num_inference_steps', numSteps)
    form.append('guidance_scale',      guidanceScale)
    form.append('width',               width)
    form.append('height',              height)
    form.append('token',               token)
    if (seed !== '') form.append('seed', parseInt(seed, 10))

    try {
      const res = await fetch('/generate/upload', { method: 'POST', body: form })
      if (!res.ok) {
        let msg = `Server error ${res.status}`
        try { msg = (await res.json()).detail } catch {}
        if (res.status === 401) { handleLogout(); return }
        throw new Error(msg)
      }
      const blob = await res.blob()
      setOutputImage(prev => { if (prev) URL.revokeObjectURL(prev); return URL.createObjectURL(blob) })
    } catch (e) {
      setError(e.message)
    } finally {
      setIsLoading(false)
    }
  }, [inputFile, prompt, strength, numSteps, guidanceScale, seed, width, height, token, handleLogout])

  const handleDownload = useCallback(() => {
    if (!outputImage) return
    const a = document.createElement('a')
    a.href = outputImage
    a.download = `flux-${Date.now()}.png`
    a.click()
  }, [outputImage])

  const canGenerate = !!inputFile && prompt.trim().length > 0 && !isLoading

  if (!user) return <AuthPage onAuth={handleAuth} />

  return (
    <div className="app">
      {/* Subtle grid overlay */}
      <div className="grid-bg" aria-hidden />

      {/* ── Header ── */}
      <header className="header">
        <div className="brand">
          <span className="brand-name">FLUX</span>
          <span className="brand-tag">img2img</span>
        </div>
        <div className="header-right">
          <div className={`status status--${serverStatus}`}>
            <span className="status__dot" />
            <span className="status__label">
              {serverStatus === 'online'   ? 'Pipeline Ready'  :
               serverStatus === 'loading'  ? 'Loading Model…'  :
               serverStatus === 'checking' ? 'Connecting…'     : 'Offline'}
            </span>
          </div>
          <div className="user-pill">
            <span className="user-pill__name">{user}</span>
            <button className="user-pill__logout" onClick={handleLogout}>Sign out</button>
          </div>
        </div>
      </header>

      {/* ── Nav tabs ── */}
      <nav className="nav">
        <button
          className={`nav-tab ${page === 'single' ? 'nav-tab--active' : ''}`}
          onClick={() => setPage('single')}
        >
          Img2Img
        </button>
        <button
          className={`nav-tab ${page === 'prompts' ? 'nav-tab--active' : ''}`}
          onClick={() => setPage('prompts')}
        >
          Prompts
        </button>
      </nav>

      {page === 'prompts' && (
        <PromptTemplates
          onSelect={(p, tab) => { setPrompt(p); setPage(tab) }}
        />
      )}

      {/* ── Main panels ── */}
      {page === 'single' && <><main className="workspace">

        {/* Input panel */}
        <section className="panel">
          <p className="panel__label">INPUT</p>

          <div
            className={`dropzone ${isDragging ? 'dropzone--over' : ''} ${inputPreview ? 'dropzone--filled' : ''}`}
            onDragEnter={(e) => { e.preventDefault(); setIsDragging(true)  }}
            onDragOver={(e)  => { e.preventDefault(); setIsDragging(true)  }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => !inputPreview && fileInputRef.current?.click()}
          >
            {inputPreview ? (
              <>
                <img src={inputPreview} alt="Input preview" className="dropzone__img" />
                <button
                  className="dropzone__replace"
                  onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click() }}
                >
                  Replace
                </button>
              </>
            ) : (
              <div className="dropzone__hint">
                <svg className="dropzone__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M4 16.5V18a2 2 0 002 2h12a2 2 0 002-2v-1.5" strokeLinecap="round"/>
                  <path d="M12 3v13M8 7l4-4 4 4" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
                <span className="dropzone__text">Drop image here</span>
                <span className="dropzone__sub">
                  or{' '}
                  <button
                    className="inline-link"
                    onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click() }}
                  >
                    browse files
                  </button>
                </span>
              </div>
            )}
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            style={{ display: 'none' }}
            onChange={(e) => applyFile(e.target.files[0])}
          />

          <p className="panel__label panel__label--sm">SAMPLES</p>
          <div className="samples">
            {SAMPLES.map((s) => (
              <button key={s.name} className="sample" onClick={() => handleSample(s)} title={s.name}>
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

      {/* ── Controls ── */}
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
                <span className="adv-field__name">Strength <em>{strength.toFixed(2)}</em></span>
                <input type="range" min="0" max="1" step="0.05" value={strength}
                  onChange={(e) => setStrength(parseFloat(e.target.value))} />
              </label>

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
      </>}
    </div>
  )
}
