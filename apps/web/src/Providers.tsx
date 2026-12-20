import { useEffect, useState, type FormEvent } from 'react'
import { Check, Link2 } from 'lucide-react'
import { useLocation } from 'react-router'
import { browserClient, failure, guest, RequestError, sessionEnded, type Client } from './api'
import { Busy, Notice, PageTitle, useAccount, useResource } from './ui'
import github from './assets/github.svg'
import google from './assets/google.png'

const providers = {
  google: { name: 'Google', icon: google, endpoint: 'https://accounts.google.com/o/oauth2/v2/auth' },
  github: { name: 'GitHub', icon: github, endpoint: 'https://github.com/login/oauth/authorize' },
}
type Provider = keyof typeof providers
type Availability = Record<Provider, boolean>
const choices = Object.keys(providers) as Provider[]

export function callbackError(result: string | null) {
  switch (result) {
    case null: return ''
    case 'denied': return 'Authorization was cancelled. No account changes were made.'
    case 'not_linked': return 'Sign in with your password first, then open Sign-in methods to link your account.'
    case 'conflict': return 'That identity is already linked. Use a different identity or contact your administrator.'
    default: return 'We couldn’t finish authorization. Try again or use your password.'
  }
}

// Follow only a configured provider's authorization endpoint, never an arbitrary redirect.
export function providerUrl(provider: Provider, value: string) {
  const target = new URL(value)
  const params = target.searchParams
  if (target.origin + target.pathname !== providers[provider].endpoint || target.username ||
      target.password || target.hash || !params.get('state') || !params.get('code_challenge') ||
      params.get('code_challenge_method') !== 'S256' ||
      ['access_token', 'client_secret', 'code_verifier', 'id_token'].some(key => params.has(key))) {
    throw new RequestError(400)
  }
  return target.href
}

function ProviderIcon({provider}: {provider: Provider}) {
  return <span className="provider-icon"><img src={providers[provider].icon} width="20" height="20" alt=""/></span>
}

function useProviders() {
  const [available, setAvailable] = useState<Availability>()
  const [error, setError] = useState(false)
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    const ctrl = new AbortController()
    guest<Availability>('/auth/oauth/providers', undefined, ctrl.signal).then(
      response => { if (!ctrl.signal.aborted) setAvailable(response.value) },
      () => { if (!ctrl.signal.aborted) setError(true) },
    )
    return () => ctrl.abort()
  }, [revision])
  const unavailable = choices.filter(p => available?.[p] !== true).map(p => providers[p].name)
  const status = error ? <button className="ghost" type="button"
    onClick={() => { setError(false); setRevision(n => n + 1) }}>Retry loading sign-in options</button>
    : available && unavailable.length > 0 ? <p className="config-note">
      {unavailable.join(' and ')} {unavailable.length > 1 ? 'are' : 'is'} unavailable until configured.
    </p> : null
  return { available, status }
}

async function authorize(api: Client, provider: Provider, password?: string) {
  const body = password === undefined
    ? { channel: 'web', intent: 'login' }
    : { channel: 'web', intent: 'link', password }
  const { value } = await api<{authorizationUrl: string}>('/auth/oauth/'+provider+'/start',
    { method: 'POST', body: JSON.stringify(body) })
  window.location.assign(providerUrl(provider, value.authorizationUrl))
}

export function ProviderLogin({locked, setBusy}: {locked: boolean; setBusy: (busy: boolean) => void}) {
  const {available, status} = useProviders()
  const [error, setError] = useState('')
  async function open(provider: Provider) {
    setBusy(true)
    setError('')
    try {
      await authorize(await browserClient(), provider)
    } catch (e) {
      setError(failure(e).message)
      setBusy(false)
    }
  }
  return <div className="provider-login">
    <div className="divider">or</div>
    {choices.map(p => <button type="button" key={p} className="provider-button secondary"
      disabled={locked || available?.[p] !== true} onClick={() => open(p)}>
      <ProviderIcon provider={p}/>Continue with {providers[p].name}
    </button>)}
    {status}
    {error && <Notice>{error}</Notice>}
  </div>
}

export function SignInMethods() {
  const { api, offline, session } = useAccount()
  const location = useLocation()
  const { available, status } = useProviders()
  const { resource, fallback } = useResource<Availability>('/auth/oauth/links')
  const [provider, setProvider] = useState<Provider>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function link(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!provider || busy || offline || !available?.[provider]) return
    const field = event.currentTarget.elements.namedItem('password') as HTMLInputElement
    const password = field.value
    field.value = ''
    setBusy(true)
    setError('')
    try {
      await authorize(api, provider, password)
    } catch (e) {
      const failureInfo = failure(e)
      if (failureInfo.status === 401 && failureInfo.problem.code === 'invalid_session') {
        window.dispatchEvent(new Event(sessionEnded))
      } else {
        setError(failureInfo.problem.code === 'invalid_credentials'
          ? 'Your password was not accepted. Try again.' : failureInfo.message)
      }
      setBusy(false)
    }
  }
  return <div className="editor stack">
    <PageTitle title="Sign-in methods" intro="Link an existing identity to use it the next time you sign in. Your project access stays the same."/>
    {!provider && !!location.state?.oauth && <Notice>{callbackError(location.state.oauth)}</Notice>}
    {!resource ? fallback : <>
      <ul className="panel member-list">
        {choices.map(p => <li key={p}>
          <ProviderIcon provider={p}/><strong>{providers[p].name}</strong>
          {resource.value[p] ? <span className="linked"><Check/>Linked</span>
            : <button className="secondary" type="button"
              disabled={offline || busy || available?.[p] !== true || !!provider}
              onClick={() => {setProvider(p); setError('')}}>
              <Link2/>Link {providers[p].name}
            </button>}
        </li>)}
      </ul>
      {status}
      {provider && <form onSubmit={link} className="stack panel">
        <h2>Link {providers[provider].name}</h2>
        <p>Confirm the Qualivern password for {session.displayName}. Then choose the {providers[provider].name} account you want to link.</p>
        <div className="field">
          <label htmlFor="confirm-password">Current password</label>
          <input type="password" id="confirm-password" name="password" autoComplete="current-password"
            required autoFocus readOnly={busy}/>
        </div>
        {error && <Notice>{error}</Notice>}
        {busy && <Busy>Opening {providers[provider].name}…</Busy>}
        <div className="actions">
          <button type="button" className="secondary" disabled={busy} onClick={() => setProvider(undefined)}>Cancel</button>
          <button type="submit" className="primary" disabled={busy || offline}>Continue to {providers[provider].name}</button>
        </div>
      </form>}
    </>}
  </div>
}
