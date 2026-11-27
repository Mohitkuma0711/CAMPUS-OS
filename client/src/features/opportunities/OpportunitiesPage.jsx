import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  BriefcaseBusiness,
  CheckCircle2,
  FileUp,
  LoaderCircle,
  LogOut,
  MapPin,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { opportunityRequest } from './api.js'
import { isSupabaseConfigured, supabase } from './supabase.js'
import './OpportunitiesPage.css'

const EMPTY_PREFERENCES = {
  jobRole: '',
  location: '',
  experienceLevel: 'Entry level',
  jobType: 'internship',
}

async function loadWorkspaceData(token) {
  const [jobData, applicationData] = await Promise.all([
    opportunityRequest('/api/jobs', { token }),
    opportunityRequest('/api/applications', { token }),
  ])
  return { jobs: jobData.jobs || [], applications: applicationData.applications || [], stats: jobData.stats }
}

function formatDate(value) {
  if (!value) return 'Just now'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

export default function OpportunitiesPage() {
  const [session, setSession] = useState(null)
  const [authReady, setAuthReady] = useState(!isSupabaseConfigured)
  const [user, setUser] = useState(null)
  const [authMode, setAuthMode] = useState('login')
  const [authValues, setAuthValues] = useState({ name: '', email: '', password: '' })
  const [preferences, setPreferences] = useState(EMPTY_PREFERENCES)
  const [activeTab, setActiveTab] = useState('discover')
  const [jobs, setJobs] = useState([])
  const [applications, setApplications] = useState([])
  const [stats, setStats] = useState(null)
  const [sourceWarnings, setSourceWarnings] = useState([])
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [isDiscovering, setIsDiscovering] = useState(false)
  const [trackingJobId, setTrackingJobId] = useState('')
  const [uploading, setUploading] = useState(false)

  useEffect(() => {
    if (!supabase) return undefined

    let active = true
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) return
      setSession(nextSession)
      setUser(null)
      setJobs([])
      setApplications([])
      setStats(null)
      setAuthReady(true)
    })

    supabase.auth.getSession().then(({ data, error: sessionError }) => {
      if (!active) return
      if (sessionError) setError(sessionError.message)
      setSession(data.session)
      setAuthReady(true)
    })
    return () => {
      active = false
      subscription.unsubscribe()
    }
  }, [])

  useEffect(() => {
    if (!session?.access_token) return undefined

    let cancelled = false
    async function restoreWorkspace() {
      try {
        const account = await opportunityRequest('/api/auth/me', { token: session.access_token })
        if (cancelled) return
        setUser(account.user)
        const accountPreferences = account.user.preferences
        if (accountPreferences) {
          setPreferences({
            jobRole: accountPreferences.jobRole || '',
            location: accountPreferences.location || '',
            experienceLevel: accountPreferences.experienceLevel || 'Entry level',
            jobType: accountPreferences.jobType || 'internship',
          })
        }
        const data = await loadWorkspaceData(session.access_token)
        if (cancelled) return
        setJobs(data.jobs)
        setApplications(data.applications)
        setStats(data.stats)
      } catch (loadError) {
        if (!cancelled) setError(`Could not load your opportunities: ${loadError.message}`)
      }
    }

    restoreWorkspace()
    return () => {
      cancelled = true
    }
  }, [session?.access_token])

  function updateAuthValue(event) {
    setAuthValues((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  function updatePreference(event) {
    setPreferences((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  async function submitAuth(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    setIsLoading(true)
    try {
      if (!supabase) throw new Error('Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in env/.env.')
      if (authMode === 'signup') {
        const { data, error: signupError } = await supabase.auth.signUp({
          email: authValues.email,
          password: authValues.password,
          options: {
            data: { name: authValues.name.trim() },
            emailRedirectTo: `${window.location.origin}/opportunities`,
          },
        })
        if (signupError) throw signupError
        if (!data.session) {
          setAuthMode('login')
          setMessage('Account created. Check your email to confirm your address, then sign in.')
        }
      } else {
        const { error: signinError } = await supabase.auth.signInWithPassword({
          email: authValues.email,
          password: authValues.password,
        })
        if (signinError) throw signinError
      }
    } catch (authError) {
      setError(authError.message)
    } finally {
      setIsLoading(false)
    }
  }

  async function discoverJobs(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    setSourceWarnings([])
    if (!user?.hasResume) {
      setActiveTab('resume')
      setError('Upload a PDF resume before discovering matched jobs.')
      return
    }

    setIsDiscovering(true)
    try {
      const data = await opportunityRequest('/api/jobs/discover', {
        method: 'POST',
        token: session.access_token,
        body: { preferences, maxResults: 12 },
      })
      setJobs(data.jobs || [])
      setStats(data.stats || null)
      setSourceWarnings(data.warnings || [])
      if (data.user) setUser(data.user)
      setMessage(data.message || `Found ${data.jobs?.length || 0} matching public listings.`)
    } catch (discoverError) {
      setError(discoverError.message)
    } finally {
      setIsDiscovering(false)
    }
  }

  async function uploadResume(event) {
    event.preventDefault()
    const form = event.currentTarget
    const file = form.elements.resume.files[0]
    if (!file) return
    if (file.size > 10 * 1024 * 1024) {
      setError('Choose a PDF that is 10 MB or smaller.')
      return
    }

    setError('')
    setMessage('')
    setUploading(true)
    const body = new FormData()
    body.append('file', file)
    try {
      const data = await opportunityRequest('/api/resume/upload', {
        method: 'POST',
        token: session.access_token,
        body,
      })
      setUser(data.user)
      setMessage(data.message)
      form.reset()
    } catch (uploadError) {
      setError(uploadError.message)
    } finally {
      setUploading(false)
    }
  }

  async function trackApplication(job) {
    setError('')
    setMessage('')
    setTrackingJobId(job.id)
    try {
      const data = await opportunityRequest('/api/applications/track', {
        method: 'POST',
        token: session.access_token,
        body: { jobId: job.id },
      })
      setApplications((current) => [
        data.application,
        ...current.filter((application) => application.jobId !== job.id),
      ])
      setJobs((current) => current.map((item) => (
        item.id === job.id ? { ...item, applicationStatus: 'Pending' } : item
      )))
      setMessage(data.application.message)
    } catch (trackError) {
      setError(trackError.message)
    } finally {
      setTrackingJobId('')
    }
  }

  function signOut() {
    supabase?.auth.signOut().then(({ error: signoutError }) => {
      if (signoutError) setError(signoutError.message)
    })
  }

  if (!authReady) {
    return <main className="opportunities-page"><p role="status">Checking your Supabase session…</p></main>
  }

  if (!session?.access_token) {
    return (
      <main className="opportunities-page">
        <section className="opportunity-intro">
          <span className="eyebrow"><BriefcaseBusiness size={15} /> OPPORTUNITIES</span>
          <h1>Find a role that fits <em>you.</em></h1>
          <p>Discover public job listings matched to your resume, then keep your applications organized in one place.</p>
        </section>
        {!isSupabaseConfigured && (
          <p className="opportunity-alert is-error" role="alert">
            Supabase Auth is not configured. Add VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY to env/.env, then restart Vite.
          </p>
        )}
        <section className="opportunity-auth-card">
          <div className="opportunity-card-heading">
            <h2>{authMode === 'signup' ? 'Create your account' : 'Welcome back'}</h2>
            <p>Sign in securely with your Supabase account. Resume drafts remain local to this browser.</p>
          </div>
          <form onSubmit={submitAuth} className="opportunity-form">
            {authMode === 'signup' && (
              <label>
                Name
                <input name="name" value={authValues.name} onChange={updateAuthValue} autoComplete="name" minLength="2" required />
              </label>
            )}
            <label>
              Email
              <input name="email" type="email" value={authValues.email} onChange={updateAuthValue} autoComplete="email" required />
            </label>
            <label>
              Password
              <input name="password" type="password" value={authValues.password} onChange={updateAuthValue} autoComplete={authMode === 'signup' ? 'new-password' : 'current-password'} minLength="8" required />
              {authMode === 'signup' && <small>Use at least 8 characters.</small>}
            </label>
            {error && <p className="opportunity-alert is-error" role="alert">{error}</p>}
            {message && <p className="opportunity-alert is-success" role="status">{message}</p>}
            <button className="primary-button" type="submit" disabled={isLoading}>
              {isLoading ? <LoaderCircle className="is-spinning" size={16} /> : null}
              {isLoading ? 'Please wait…' : authMode === 'signup' ? 'Create account' : 'Sign in'}
            </button>
          </form>
          <p className="opportunity-auth-switch">
            {authMode === 'signup' ? 'Already have an account?' : 'New to Opportunities?'}
            <button type="button" className="text-button" onClick={() => { setError(''); setAuthMode(authMode === 'signup' ? 'login' : 'signup') }}>
              {authMode === 'signup' ? 'Sign in' : 'Create an account'}
            </button>
          </p>
          <p className="opportunity-dry-run"><ShieldCheck size={16} /> Supabase manages your sign-in. Application tracking is dry-run only; nothing is submitted for you.</p>
        </section>
      </main>
    )
  }

  return (
    <main className="opportunities-page">
      <section className="opportunity-dashboard-heading">
        <div>
          <span className="eyebrow"><BriefcaseBusiness size={15} /> OPPORTUNITIES</span>
          <h1>Make your next move, <em>{user?.name?.split(' ')[0] || 'with confidence'}.</em></h1>
          <p>Find relevant public listings and keep your application pipeline together.</p>
        </div>
        <button type="button" className="opportunity-signout" onClick={signOut}>
          <LogOut size={16} /> Sign out
        </button>
      </section>

      <div className="opportunity-safety-note"><ShieldCheck size={17} /> Dry-run only: applications are added to your tracker; no external forms are submitted.</div>
      {error && <p className="opportunity-alert is-error" role="alert">{error}</p>}
      {message && <p className="opportunity-alert is-success" role="status">{message}</p>}

      <section className="opportunity-stat-strip" aria-label="Opportunity summary">
        <div><span>Saved listings</span><strong>{jobs.length}</strong></div>
        <div><span>Tracked applications</span><strong>{stats?.totalApplied ?? applications.length}</strong></div>
        <div><span>Resume</span><strong>{user?.hasResume ? 'Uploaded' : 'Needed'}</strong></div>
      </section>

      <div className="opportunity-workspace">
        <nav className="opportunity-tabs" aria-label="Opportunities sections">
          <button type="button" role="tab" aria-selected={activeTab === 'discover'} onClick={() => setActiveTab('discover')}><Search size={16} /> Find jobs</button>
          <button type="button" role="tab" aria-selected={activeTab === 'resume'} onClick={() => setActiveTab('resume')}><FileUp size={16} /> Resume</button>
          <button type="button" role="tab" aria-selected={activeTab === 'applications'} onClick={() => setActiveTab('applications')}><CheckCircle2 size={16} /> Applications</button>
        </nav>

        {activeTab === 'discover' && (
          <section className="opportunity-panel" role="tabpanel">
            <div className="opportunity-panel-heading">
              <div><span className="eyebrow">PERSONALIZED SEARCH</span><h2>Tell us what you’re looking for</h2></div>
              <span className="opportunity-source-note">Public listings only</span>
            </div>
            <form className="opportunity-search-form" onSubmit={discoverJobs}>
              <label>
                Job title or role
                <input name="jobRole" value={preferences.jobRole} onChange={updatePreference} placeholder="e.g. Frontend Developer" minLength="2" required />
              </label>
              <label>
                Location
                <span className="input-with-icon"><MapPin size={16} /><input name="location" value={preferences.location} onChange={updatePreference} placeholder="City, state, or remote" minLength="2" required /></span>
              </label>
              <label>
                Experience level
                <select name="experienceLevel" value={preferences.experienceLevel} onChange={updatePreference}>
                  <option>Entry level</option><option>Internship</option><option>Junior</option><option>Mid level</option><option>Senior</option>
                </select>
              </label>
              <label>
                Job type
                <select name="jobType" value={preferences.jobType} onChange={updatePreference}>
                  <option value="internship">Internship</option><option value="full-time">Full-time</option>
                </select>
              </label>
              <button className="primary-button" type="submit" disabled={isDiscovering}>
                {isDiscovering ? <LoaderCircle className="is-spinning" size={16} /> : <Search size={16} />}
                {isDiscovering ? 'Searching public listings…' : 'Find matching jobs'}
              </button>
            </form>
            {!user?.hasResume && <p className="opportunity-inline-note">Upload a PDF resume to enable matching and scoring. <button className="text-button" type="button" onClick={() => setActiveTab('resume')}>Upload resume</button></p>}
            {sourceWarnings.length > 0 && <p className="opportunity-inline-note">Some job sources were unavailable: {sourceWarnings.join('; ')}</p>}
            <div className="opportunity-job-list">
              {jobs.length === 0 ? (
                <div className="opportunity-empty"><Search size={23} /><strong>Your matches will appear here</strong><span>Search public listings to see roles scored against your resume.</span></div>
              ) : jobs.map((job) => (
                <article className="opportunity-job-card" key={job.id}>
                  <div className="opportunity-job-topline"><span>{job.source || 'Public listing'}</span><strong>{Math.round(job.matchScore || 0)}% match</strong></div>
                  <h3>{job.title}</h3>
                  <p className="opportunity-company">{job.company} <span>·</span> {job.location}</p>
                  {job.description && <p className="opportunity-job-description">{job.description.slice(0, 250)}{job.description.length > 250 ? '…' : ''}</p>}
                  <div className="opportunity-job-actions">
                    <a href={job.link} target="_blank" rel="noreferrer">View original listing <ArrowUpRight size={15} /></a>
                    <button type="button" className="small-action" onClick={() => trackApplication(job)} disabled={trackingJobId === job.id || job.applicationStatus === 'Pending'}>
                      {trackingJobId === job.id ? 'Adding…' : job.applicationStatus === 'Pending' ? 'In tracker' : 'Track (dry-run)'}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </section>
        )}

        {activeTab === 'resume' && (
          <section className="opportunity-panel" role="tabpanel">
            <div className="opportunity-panel-heading">
              <div><span className="eyebrow">RESUME PROFILE</span><h2>{user?.hasResume ? 'Your resume is ready' : 'Upload your resume'}</h2></div>
              {user?.hasResume && <span className="resume-ready"><CheckCircle2 size={16} /> Ready to match</span>}
            </div>
            <p className="opportunity-panel-copy">Upload a text-readable PDF (up to 10 MB). The service parses it to compare your skills with public job listings.</p>
            <form className="opportunity-upload-form" onSubmit={uploadResume}>
              <label className="opportunity-file-picker">
                <FileUp size={22} />
                <span>Choose a PDF resume</span>
                <small>PDF only · maximum 10 MB</small>
                <input name="resume" type="file" accept="application/pdf,.pdf" required />
              </label>
              <button className="primary-button" type="submit" disabled={uploading}>
                {uploading ? <LoaderCircle className="is-spinning" size={16} /> : null}
                {uploading ? 'Uploading…' : 'Upload and parse'}
              </button>
            </form>
            {user?.hasResume && <p className="opportunity-inline-note">Uploading another PDF replaces the resume currently used for matching.</p>}
            <div className="opportunity-privacy-note"><ShieldCheck size={17} /><p>Your resume is stored with your Opportunities account. If an OpenAI API key is configured by the service operator, resume text may be sent to OpenAI for job tailoring.</p></div>
          </section>
        )}

        {activeTab === 'applications' && (
          <section className="opportunity-panel" role="tabpanel">
            <div className="opportunity-panel-heading">
              <div><span className="eyebrow">APPLICATION PIPELINE</span><h2>Tracked applications</h2></div>
              <span className="opportunity-source-note">Dry-run tracking only</span>
            </div>
            {applications.length === 0 ? (
              <div className="opportunity-empty"><CheckCircle2 size={23} /><strong>No applications tracked yet</strong><span>Use “Track (dry-run)” on a listing to add it here. No application is submitted.</span></div>
            ) : (
              <div className="opportunity-application-list">
                {applications.map((application) => (
                  <article className="opportunity-application-card" key={application.id}>
                    <div><span className="opportunity-status">{application.status}</span><h3>{application.jobTitle}</h3><p>{application.company} <span>·</span> {application.source}</p><small>Added {formatDate(application.appliedAt)}</small></div>
                    <a href={application.jobLink} target="_blank" rel="noreferrer">View listing <ArrowUpRight size={15} /></a>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}
      </div>
    </main>
  )
}
