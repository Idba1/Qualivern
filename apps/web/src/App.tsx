import { useEffect, useState, type FormEvent } from 'react'
import { useLocation, useNavigate, useRoutes } from 'react-router'
import { ArrowRight, Eye, EyeOff, LifeBuoy, LockKeyhole, Mail, ShieldCheck } from 'lucide-react'
import { browserClient, defaults, failure, guest, sessionEnded, type Appearance, type Client, type Session } from './api'
import { AccountContext, Brand, Busy, InputError, Notice } from './ui'
import { Workspace, ProjectEditor, Projects, ProjectArea } from './Projects'
import { AppearanceSettings, theme } from './Appearance'
import { callbackError, ProviderLogin, SignInMethods } from './Providers'

type Login = { session: Session; api: Client }
const logoutKey = 'qv:pending-logout'
const accountChange = 'qv:account-change'

async function revoke(api?: Client) {
  try {
    const client = api ?? await browserClient()
    await client('/auth/session', { method: 'DELETE' })
  } catch (error) {
    if (failure(error).status !== 401) throw error
  }
  localStorage.removeItem(logoutKey)
}

export function App() {
  const [login, setLogin] = useState<Login>()
  const [appearance, setAppearance] = useState<{value: Appearance; tag: string | null}>({ value: defaults, tag: null })
  const [stage, setStage] = useState<'loading' | 'guest' | 'ready' | 'pending' | 'error'>('loading')
  const [offline, setOffline] = useState(!navigator.onLine)
  const [message, setMessage] = useState('')
  const [cycle, setCycle] = useState(0)
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  const [callback] = useState(() => new URLSearchParams(search).get('oauth'))

  useEffect(() => {
    // The fragment is an untrusted navigation hint. The API decides who is signed in or linked.
    if (callback !== null) {
      void navigate(callback === 'signed_in' ? '/projects' : '/account', {
        replace: true, state: { oauth: callback === 'linked' ? null : callback },
      })
    }
  }, [callback, navigate])

  function clearAccount() {
    setLogin(undefined)
    setAppearance({value: defaults, tag: null})
  }
  function reload() {
    clearAccount()
    setStage('loading')
    setCycle(n => n + 1)
  }

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    function end() {
      clearAccount()
      document.title = 'Sign in · Qualivern'
      setStage('guest')
      setMessage('Your session ended. Sign in again.')
    }
    function accountChanged(event: StorageEvent) {
      if (event.key === accountChange || event.key === logoutKey) {
        // Drop old drafts immediately when another tab changes this browser's identity.
        clearAccount()
        setStage('guest')
        window.location.replace('/#/projects')
        window.location.reload()
      }
    }
    const update = () => setOffline(!navigator.onLine)
    function restore(event: PageTransitionEvent) {
      if (event.persisted) reload()
    }
    window.addEventListener(sessionEnded, end, { signal })
    window.addEventListener('storage', accountChanged, { signal })
    window.addEventListener('online', update, { signal })
    window.addEventListener('offline', update, { signal })
    window.addEventListener('pageshow', restore, { signal })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function restore() {
      if (localStorage.getItem(logoutKey)) {
        if (!signal.aborted) setStage('pending')
        return
      }
      try {
        const { value: session } = await guest<Session>('/auth/session', undefined, signal)
        const api = await browserClient(signal)
        if (!signal.aborted) {
          if (callback === 'signed_in') localStorage.setItem(accountChange, crypto.randomUUID())
          setLogin({ session, api })
        }
      } catch (e) {
        if (!signal.aborted) {
          if (callback !== null) setMessage(callbackError(callback))
          setStage(failure(e).status === 401 ? 'guest' : 'error')
        }
      }
    }
    void restore()
    return () => controller.abort()
  }, [cycle, callback])

  useEffect(() => {
    if (!login) return
    const controller = new AbortController()
    const { signal } = controller
    const remaining = Date.parse(login.session.expiresAt) - Date.now()
    const timer = window.setTimeout(() => window.dispatchEvent(new Event(sessionEnded)), Math.min(remaining, 2147483647))
    login.api<Appearance>('/me/appearance', undefined, signal).then(
      result => {
        if (!signal.aborted) {
          setAppearance(result)
          setStage('ready')
        }
      },
      error => { if (!signal.aborted && failure(error).status !== 401) setStage('error') },
    )
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [login])

  async function signOut() {
    const api = login?.api
    clearAccount()
    document.title = 'Sign in · Qualivern'
    setMessage('')
    setStage('loading')
    localStorage.setItem(logoutKey, 'pending')
    try {
      await revoke(api)
      void navigate('/projects', {replace: true})
      setStage('guest')
    } catch {
      setStage('pending')
    }
  }

  const routes = useRoutes([
      { path: '/projects/new', element: <Workspace title="New project"><ProjectEditor/></Workspace> },
      { path: '/projects/:projectId', element: <ProjectArea page="dashboard" key={pathname} /> },
      { path: '/projects/:projectId/settings', element: <ProjectArea page="settings" key={pathname} /> },
      { path: '/projects/:projectId/members', element: <ProjectArea page="members" key={pathname} /> },
      { path: '/projects/:projectId/requirements', element: <ProjectArea page="requirements" key={pathname} /> },
      { path: '/projects/:projectId/requirements/new', element: <ProjectArea page="new-requirement" key={pathname} /> },
      { path: '/projects/:projectId/requirements/:requirementId', element: <ProjectArea page="requirement" key={pathname} /> },
      { path: '/projects/:projectId/cases', element: <ProjectArea page="cases" key={pathname} /> },
      { path: '/projects/:projectId/cases/:caseId', element: <ProjectArea page="case" key={pathname} /> },
      { path: '/projects/:projectId/reviews', element: <ProjectArea page="reviews" key={pathname} /> },
      { path: '/projects/:projectId/reviews/:reviewId', element: <ProjectArea page="review" key={pathname} /> },
      { path: '/projects/:projectId/trace', element: <ProjectArea page="trace" key={pathname} /> },
      { path: '/projects/:projectId/runs', element: <ProjectArea page="runs" key={pathname} /> },
      { path: '/projects/:projectId/runs/:runId', element: <ProjectArea page="run" key={pathname} /> },
      { path: '/projects/:projectId/defects', element: <ProjectArea page="defects" key={pathname} /> },
      { path: '/projects/:projectId/defects/:defectId', element: <ProjectArea page="defect" key={pathname} /> },
      { path: '/projects/:projectId/regression', element: <ProjectArea page="regression" key={pathname} /> },
      { path: '/projects/:projectId/readiness', element: <ProjectArea page="readiness" key={pathname} /> },
      { path: '/projects/:projectId/execution', element: <ProjectArea page="execution" key={pathname} /> },
      { path: '/projects/:projectId/reports', element: <ProjectArea page="reports" key={pathname} /> },
      { path: '/projects/:projectId/reports/:reportId', element: <ProjectArea page="report" key={pathname} /> },
      { path: '/projects/:projectId/regression/:scopeId', element: <ProjectArea page="scope" key={pathname} /> },
      { path: '/projects/:projectId/baselines/:baselineId/impact', element: <ProjectArea page="baseline-impact" key={pathname} /> },
      { path: '/projects/:projectId/impact/:impactId', element: <ProjectArea page="impact" key={pathname} /> },
      { path: '/appearance', element: <Workspace title="Appearance"><AppearanceSettings /></Workspace> },
      { path: '/account', element: <Workspace title="Sign-in methods"><SignInMethods /></Workspace> },
      { path: '*', element: <Workspace title="Projects"><Projects/></Workspace> },
  ])

  if (stage === 'ready' && login) {
    return <AccountContext value={{...login, appearance, setAppearance, offline, signOut}}>
      <div className="app" {...theme(appearance.value)}>{routes}</div>
    </AccountContext>
  }
  return <div className="app auth" {...theme(defaults)}>
    <header><Brand/><span className="auth-caption"><ShieldCheck/> Secure workspace</span></header>
    <main>
      <div className="auth-panel panel">
        {stage === 'guest' ? <SignIn message={message} offline={offline} onLogin={user => {
          localStorage.setItem(accountChange, crypto.randomUUID())
          setStage('loading')
          setMessage('')
          setLogin(user)
          if (callback !== null) void navigate('/projects', {replace: true})
        }} /> : stage === 'loading' ? <Busy>Checking your session…</Busy>
          : stage === 'pending' ? <div className="stack">
            <h1>Signed out on this device</h1>
            <Notice>Server sign-out is still pending. Reconnect and finish signing out before using this workspace.</Notice>
            <button className="primary" disabled={offline} onClick={signOut}>Finish signing out</button>
          </div> : <div className="stack">
            <h1>Workspace unavailable</h1>
            <Notice>We couldn’t load your account. Check your connection and retry.</Notice>
            <button className="primary" onClick={reload}>Try again</button>
            {login && <button className="secondary" onClick={signOut}>Sign out</button>}
          </div>}
      </div>
    </main>
    <footer>Qualivern <span>Quality Engineering Platform</span></footer>
  </div>
}

function SignIn({onLogin, offline, message}: { onLogin: (login: Login) => void; offline: boolean; message: string }) {
  const [visible, setVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(message)
  const [invalid, setInvalid] = useState({email: false, password: false})

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const email = form.elements.namedItem('email') as HTMLInputElement
    const password = form.elements.namedItem('password') as HTMLInputElement
    setError('')
    setInvalid({email: !email.validity.valid, password: !password.validity.valid})
    if (!email.validity.valid || !password.validity.valid) {
      ;(!email.validity.valid ? email : password).focus()
      return
    }
    setBusy(true)
    try {
      const login = await browserClient()
      const { value } = await login<Session>('/auth/web-sessions', {
        method: 'POST', body: JSON.stringify({ email: email.value.trim(), password: password.value }),
      })
      password.value = ''
      onLogin({ session: value, api: await browserClient() })
    } catch (e) {
      password.value = ''
      setVisible(false)
      const problem = failure(e)
      setError([401,403,422].includes(problem.status) ? 'Sign-in failed. Check your email address and password.' : problem.message)
    } finally {
      setBusy(false)
    }
  }

  return <>
    <div className="login-copy">
      <h1>Sign in to Qualivern</h1>
      <p>Use your work email or a linked account.</p>
    </div>
    {(error || offline) && <Notice>{offline ? 'You’re offline. Reconnect to sign in.' : error}</Notice>}
    <form className="stack" onSubmit={submit} noValidate>
      <div className="field">
        <label htmlFor="email">Email address</label>
        <div className="adorned"><Mail/><input id="email" name="email" type="email" autoComplete="username"
          required readOnly={busy} placeholder="name@company.com"
          aria-invalid={invalid.email} aria-describedby={invalid.email ? 'email-error' : undefined} /></div>
        <InputError id="email-error">{invalid.email && 'Enter a valid email address.'}</InputError>
      </div>
      <div className="field">
        <label htmlFor="password">Password</label>
        <div className="adorned"><LockKeyhole/><input id="password" type={visible?'text':'password'}
          name="password" required readOnly={busy} autoComplete="current-password" placeholder="Enter your password"
          aria-invalid={invalid.password} aria-describedby={invalid.password ? 'password-error' : undefined}/>
          <button className="icon-button" type="button" aria-label={visible?'Hide password':'Show password'}
            onClick={() => setVisible(!visible)}>{visible ? <EyeOff/> : <Eye/>}</button>
        </div>
        <InputError id="password-error">{invalid.password && 'Enter your password.'}</InputError>
      </div>
      <button type="submit" className="primary" disabled={busy || offline}>
        {busy ? 'Signing in…' : <>Sign in <ArrowRight/></>}
      </button>
    </form>
    <ProviderLogin locked={busy || offline} setBusy={setBusy}/>
    <div className="help"><LifeBuoy/><div><strong>Need access?</strong>
      <p>Contact your workspace administrator to request an account or reset your password.</p>
    </div></div>
  </>
}
