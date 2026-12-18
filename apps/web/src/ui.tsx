import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useBlocker } from 'react-router'
import { AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, LoaderCircle, RotateCw } from 'lucide-react'
import { failure, newIntent, RequestError, type Appearance, type Client, type Page, type Resource, type Session } from './api'

export type Account = {
  session: Session
  api: Client
  appearance: Resource<Appearance>
  setAppearance: (saved: Resource<Appearance>) => void
  offline: boolean
  signOut: () => void
}
export const AccountContext = createContext<Account | null>(null)
export function useAccount() {
  const account = useContext(AccountContext)
  if (!account) throw new Error('Missing account context')
  return account
}

export function Brand() {
  return <div className="brand"><svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
    <rect width="36" height="36" rx="9" fill="#3730A3"/>
    <circle cx="17.5" cy="17" r="10" stroke="white" strokeWidth="2.6" fill="none"/>
    <path d="M13 17l3.3 3.3L23 13.4M23 24l5 5" stroke="white" strokeWidth="2.6" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
  </svg><span>Qualivern</span></div>
}

export function Avatar({ name }: { name: string }) {
  return <span className="avatar" aria-hidden="true">{name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase()}</span>
}
export const label = (value: string) => value.split('_').map(part => part.slice(0, 1).toUpperCase() + part.slice(1)).join(' ')

export function Busy({ children = 'Loading…' }: { children?: ReactNode }) {
  return <p role="status" className="busy"><LoaderCircle className="spin" />{children}</p>
}
export function Notice({ children, ok = false }: { children: ReactNode; ok?: boolean }) {
  return <div className={ok ? 'notice success' : 'notice error'} role={ok ? 'status' : 'alert'}>
    {ok ? <CheckCircle2 /> : <AlertCircle />}<span>{children}</span>
  </div>
}
export function InputError({ id, children }: { id: string; children?: ReactNode }) {
  return children && <span className="input-error" role="alert" id={id}>{children}</span>
}
export function PageTitle({ title, intro, children }: { title: string; intro?: string; children?: ReactNode }) {
  return <header className="page-title">
    <div><h1>{title}</h1>{intro && <p>{intro}</p>}</div>{children}
  </header>
}

export function useResource<T>(path: string) {
  const { api } = useAccount()
  const [result, setResult] = useState<{ path: string; resource?: Resource<T>; error?: RequestError }>()
  const [revision, refresh] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setResult(undefined)
    if (!path) return
    api<T>(path, undefined, controller.signal).then(
      resource => { if (!controller.signal.aborted) setResult({ path, resource }) },
      error => { if (!controller.signal.aborted) setResult({ path, error: failure(error) }) },
    )
    return () => controller.abort()
  }, [path, api, revision])
  const current = result?.path === path ? result : null
  const fallback = current?.error
    ? <div className="stack"><Notice>{current.error.message}</Notice>
      <button className="secondary fit" onClick={() => refresh(i => i + 1)}><RotateCw/> Try again</button></div>
    : <Busy />
  return { resource: current?.resource, fallback, refresh: () => refresh(i => i + 1) }
}

export function useList<T>(path: string) {
  const [cursors, setCursors] = useState<string[]>([])
  const cursor = cursors.at(-1)
  const query = path + (cursor ? (path.includes('?') ? '&' : '?') + 'cursor=' + encodeURIComponent(cursor) : '')
  const { resource, fallback, refresh } = useResource<Page<T>>(query)
  const next = resource?.value.nextCursor
  const controls = (next || cursor) && <div className="pager">
    <button className="secondary" disabled={!cursor} onClick={() => setCursors(cursors.slice(0,-1))}><ArrowLeft/> Previous</button>
    <span>Page {cursors.length + 1}</span>
    <button className="secondary" disabled={!next} onClick={() => next && setCursors([...cursors, next])}>Next <ArrowRight/></button>
  </div>
  return { items: resource?.value.items, fallback, controls, reload: () => { setCursors([]); refresh() } }
}

export function useWrite<T>(path: string) {
  const { api } = useAccount()
  const intent = useRef(newIntent())
  const [error, setError] = useState<RequestError>()
  const [busy, setBusy] = useState(false)
  const active = useRef(false)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function send(payload: unknown, tag?: string, onConflict?: (remote: Resource<T>) => void) {
    if (active.current) return
    active.current = true
    setBusy(true)
    setError(undefined)
    const { signal } = controller.current = new AbortController()
    try {
      const saved = await api<T>(path, intent.current(path, payload, tag), signal)
      intent.current = newIntent()
      if (!signal.aborted) return saved
    } catch (e) {
      if (signal.aborted) return
      const problem = failure(e)
      setError(problem)
      if (problem.status === 412 && onConflict) {
        try {
          const current = await api<T>(path, undefined, signal)
          if (!signal.aborted) onConflict(current)
        } catch (loadError) {
          if (!signal.aborted) setError(failure(loadError))
        }
      }
    } finally {
      active.current = false
      setBusy(false)
    }
  }
  return { error, busy, send, clear: () => setError(undefined) }
}

// Only clear a draft after explicit discard or a confirmed write.
export function useDraft(dirty: boolean) {
  const released = useRef(false)
  useBlocker(() => {
    if (!dirty || released.current) return false
    return !window.confirm('Discard your unsaved changes? Cancel to keep editing.')
  })
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => {
      if (!released.current) event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])
  return () => { released.current = true }
}

export function Conflict({ children, review, discard }: { children: ReactNode; review: () => void; discard: () => void }) {
  return <div className="conflict stack" role="alert">
    <strong>A newer version is available</strong>
    <div>Compare your draft with the latest saved values below.</div>
    {children}
    <div className="actions">
      <button type="button" className="secondary" onClick={discard}>Use saved version</button>
      <button type="button" className="primary" onClick={review}>Keep my draft</button>
    </div>
  </div>
}
