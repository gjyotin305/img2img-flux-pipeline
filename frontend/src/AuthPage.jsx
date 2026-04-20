import { useState } from 'react'

function EyeIcon({ open }) {
  return open ? (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
      <circle cx="12" cy="12" r="3"/>
    </svg>
  ) : (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
      <line x1="1" y1="1" x2="23" y2="23"/>
    </svg>
  )
}

function FluxLogo() {
  return (
    <svg className="auth-logo" viewBox="0 0 48 48" fill="none">
      <rect x="1" y="1" width="46" height="46" rx="10" stroke="currentColor" strokeWidth="1.5" strokeOpacity="0.3"/>
      <path d="M10 24 Q18 10 24 24 Q30 38 38 24" stroke="currentColor" strokeWidth="2" strokeLinecap="round" fill="none"/>
      <circle cx="24" cy="24" r="3" fill="currentColor" opacity="0.8"/>
      <circle cx="10" cy="24" r="2" fill="currentColor" opacity="0.5"/>
      <circle cx="38" cy="24" r="2" fill="currentColor" opacity="0.5"/>
    </svg>
  )
}

function pwStrength(pw) {
  if (!pw) return 0
  let s = 0
  if (pw.length >= 8) s++
  if (/[A-Z]/.test(pw)) s++
  if (/[0-9]/.test(pw)) s++
  if (/[^A-Za-z0-9]/.test(pw)) s++
  return s  // 0–4
}

const STRENGTH_LABEL = ['', 'Weak', 'Fair', 'Good', 'Strong']
const STRENGTH_COLOR = ['', 'var(--error)', 'var(--warn)', 'var(--ok)', 'var(--cyan)']

export default function AuthPage({ onAuth }) {
  const [mode,        setMode]        = useState('login')
  const [username,    setUsername]    = useState('')
  const [password,    setPassword]    = useState('')
  const [showPw,      setShowPw]      = useState(false)
  const [error,       setError]       = useState(null)
  const [loading,     setLoading]     = useState(false)
  const [animating,   setAnimating]   = useState(false)

  const strength = mode === 'signup' ? pwStrength(password) : 0

  const switchMode = () => {
    setAnimating(true)
    setError(null)
    setTimeout(() => {
      setMode(m => m === 'login' ? 'signup' : 'login')
      setPassword('')
      setShowPw(false)
      setAnimating(false)
    }, 160)
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!username.trim() || !password.trim()) return
    setLoading(true)
    setError(null)

    const endpoint = mode === 'login' ? '/auth/login' : '/auth/signup'

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: username.trim(), password }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Something went wrong.')

      if (mode === 'signup') {
        const loginRes = await fetch('/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: username.trim(), password }),
        })
        const loginData = await loginRes.json()
        if (!loginRes.ok) throw new Error(loginData.detail || 'Login after signup failed.')
        onAuth(loginData.username, loginData.token)
      } else {
        onAuth(data.username, data.token)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="grid-bg" aria-hidden />
      <div className="auth-glow" aria-hidden />

      <div className={`auth-card${animating ? ' auth-card--fade' : ''}`}>

        {/* Brand */}
        <div className="auth-brand">
          <FluxLogo />
          <div className="auth-brand-text">
            <span className="brand-name">FLUX</span>
            <span className="brand-tag">img2img</span>
          </div>
        </div>

        <div className="auth-heading">
          <h2 className="auth-title">{mode === 'login' ? 'Welcome back' : 'Create account'}</h2>
          <p className="auth-subtitle">
            {mode === 'login'
              ? 'Sign in to start generating'
              : 'Join to access the pipeline'}
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <label className="auth-field">
            <span className="auth-field__label">Username</span>
            <input
              className="auth-field__input"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="your username"
              disabled={loading}
              autoFocus
            />
          </label>

          <label className="auth-field">
            <span className="auth-field__label">Password</span>
            <div className="auth-pw-wrap">
              <input
                className="auth-field__input auth-field__input--pw"
                type={showPw ? 'text' : 'password'}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                disabled={loading}
              />
              <button
                type="button"
                className="auth-pw-toggle"
                onClick={() => setShowPw(v => !v)}
                tabIndex={-1}
                aria-label={showPw ? 'Hide password' : 'Show password'}
              >
                <EyeIcon open={showPw} />
              </button>
            </div>

            {/* Strength bar — only in signup mode */}
            {mode === 'signup' && password.length > 0 && (
              <div className="auth-strength">
                <div className="auth-strength__bars">
                  {[1,2,3,4].map(i => (
                    <div
                      key={i}
                      className="auth-strength__bar"
                      style={{ background: i <= strength ? STRENGTH_COLOR[strength] : 'var(--border)' }}
                    />
                  ))}
                </div>
                <span className="auth-strength__label" style={{ color: STRENGTH_COLOR[strength] }}>
                  {STRENGTH_LABEL[strength]}
                </span>
              </div>
            )}
          </label>

          {error && <div className="auth-error">{error}</div>}

          <button
            className="auth-btn"
            type="submit"
            disabled={loading || !username.trim() || !password.trim()}
          >
            {loading
              ? <><span className="gen-btn__spinner" />{mode === 'login' ? 'Signing in…' : 'Creating…'}</>
              : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <p className="auth-toggle">
          {mode === 'login' ? "Don't have an account? " : 'Already have an account? '}
          <button className="inline-link" onClick={switchMode}>
            {mode === 'login' ? 'Sign Up' : 'Sign In'}
          </button>
        </p>
      </div>
    </div>
  )
}
