import { useEffect, useState, type ReactNode } from 'react'
import { Check, CircleCheck, Monitor, Moon, RotateCcw, Sun } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router'
import { accents, backgrounds, defaults, modes, type Appearance, type Resource } from './api'
import { Conflict, label, Notice, PageTitle, useAccount, useDraft, useWrite } from './ui'

export function theme({mode, accent, background}: Appearance) {
  return { 'data-mode': mode, 'data-accent': accent, 'data-background': background }
}

function summarize(value: Appearance) {
  return [label(value.mode), label(value.accent), label(value.background), value.deviceColor ? 'Device color requested' : 'Manual accent'].join(' · ')
}

function Choice({name, value, selected, set, children}: {
  name: string; value: string; selected: string; set: () => void; children: ReactNode
}) {
  return <label className="choice">
    <input className="sr-only" type="radio" checked={selected === value} value={value} name={name} onChange={set}/>
    {children}
    <Check className="check"/>
  </label>
}

export function AppearanceSettings() {
  const { appearance, setAppearance, offline } = useAccount()
  const [draft, setDraft] = useState(appearance.value)
  const [saved, setSaved] = useState(false)
  const [conflict, setConflict] = useState<Resource<Appearance>>()
  const save = useWrite<Appearance>('/me/appearance')
  const dirty = summarize(draft) !== summarize(appearance.value)
  useDraft(dirty)
  const navigate = useNavigate()
  const location = useLocation()
  const from = typeof location.state?.from === 'string' && location.state.from.startsWith('/projects/')
    ? location.state.from : '/projects'
  function edit(value: Partial<Appearance>) {
    setDraft({ ...draft, ...value })
    setSaved(false)
    save.clear()
  }
  async function submit() {
    if (!appearance.tag || !dirty || conflict) return
    const result = await save.send(draft, appearance.tag, setConflict)
    if (result) {
      setAppearance(result)
      setDraft(result.value)
      setSaved(true)
    }
  }
  function resolve(keep: boolean) {
    if (!conflict) return
    setAppearance(conflict)
    if (!keep) setDraft(conflict.value)
    setConflict(undefined)
    save.clear()
  }
  useEffect(() => { document.title = 'Appearance · Qualivern' }, [])

  return <>
    <PageTitle title="Appearance" intro="Personal settings apply to your account across all projects."/>
    <section className="appearance-layout">
      <aside className="panel preview">
        <h2>Live preview</h2>
        <div className="preview-board" {...theme(draft)}>
          <div className="panel preview-card">
            <span className="preview-label">Project overview</span>
            <div className="preview-line"/><div className="preview-line short"/>
            <div className="preview-status"><CircleCheck/> Passed</div>
            <span className="preview-button">View details</span>
          </div>
        </div>
        <p aria-live="polite" aria-atomic="true">{summarize(draft)}</p>
        {conflict && <Conflict review={() => resolve(true)} discard={() => resolve(false)}>
          <strong>{summarize(conflict.value)}</strong>
        </Conflict>}
        {!conflict && save.error && <Notice>{save.error.message} Your draft is still here.</Notice>}
        {!appearance.tag && <Notice>Refresh to retrieve a current settings version before saving.</Notice>}
        {saved && <Notice ok>Preferences saved.</Notice>}
        <div className="stack preview-actions">
          <button className="primary" disabled={!dirty || !!conflict || save.busy || !appearance.tag || offline}
            onClick={submit}>{save.busy ? 'Saving…' : 'Save preferences'}</button>
          <button type="button" className="secondary" disabled={save.busy} onClick={() => edit(defaults)}><RotateCcw/>Reset to default</button>
          <button className="ghost" disabled={save.busy} onClick={() => navigate(from)}>Back</button>
        </div>
      </aside>
      <div className="panel">
        <fieldset disabled={save.busy} className="personalization">
          <legend className="sr-only">Personal appearance</legend>
          <fieldset>
            <legend>Theme mode</legend>
            <div className="choices">
              {modes.map(mode => <Choice key={mode} value={mode} selected={draft.mode} name="mode" set={() => edit({mode})}>
                {mode === 'light' ? <Sun/> : mode === 'dark' ? <Moon/> : <Monitor/>}{label(mode)}
              </Choice>)}
            </div>
            <p className="hint">System follows this device’s light or dark setting.</p>
          </fieldset>
            <div className="device">
              <div><strong id="device-color-title">Use device color</strong>
                <p id="device-color-note">Unavailable on the web. {draft.deviceColor
                  ? 'Your device preference is preserved. ' : ''}This browser uses {label(draft.accent)}.</p>
              </div>
              <input type="checkbox" role="switch" disabled checked={draft.deviceColor}
                aria-labelledby="device-color-title" aria-describedby="device-color-note"/>
            </div>
          <fieldset>
            <legend>Accent color</legend>
            <div className="choices swatches">
              {accents.map(accent => <Choice key={accent} value={accent} selected={draft.accent}
                name="accent" set={() => edit({accent})}>
                <span className="swatch" data-accent={accent}/>{label(accent)}
              </Choice>)}
            </div>
          </fieldset>
          <fieldset>
            <legend>Background style</legend>
            <div className="choices">
              {backgrounds.map(background => <Choice key={background} value={background} selected={draft.background}
                name="background" set={() => edit({background})}>
                <span className="surface-sample" {...theme({...draft, background})}/>{label(background)}
              </Choice>)}
            </div>
          </fieldset>
        </fieldset>
      </div>
    </section>
  </>
}
