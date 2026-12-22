import { useState } from 'react'
import type { Project } from './api'
import { label, Notice, PageTitle, useAccount, useResource, useWrite } from './ui'

type Choice = { id: string; label: string }
type Job = { id: string; title: string; state: string; tag: string; lines: string[]; actions: string[]; pictures: string[] }
type Board = { draft: { profile: string; tag: string } | null; projectId: string; profiles: Choice[]; cases: Choice[]; jobs: Job[] }

export function Execution({ project }: { project: Project }) {
  const path = '/projects/' + project.id + '/execution'
  const { offline } = useAccount()
  const { resource, fallback, refresh } = useResource<Board>(path)
  const write = useWrite<{ id: string }>(path, 'POST')
  const [profile, choose] = useState('')
  const [version, select] = useState('')
  const [reasons, explain] = useState<Record<string, string>>({})
  const [picture, show] = useState('')
  const image = useResource<{ png: string }>(picture ? path + '/pictures/' + encodeURIComponent(picture) : '')
  const locked = offline || write.busy
  function reload() { show(''); refresh() }
  async function send(body: unknown, tag?: string) {
    if (await write.send(body, tag)) reload()
  }
  if (!resource) return fallback
  const data = resource.value
  const saved = data.profiles.find(p => p.id === data.draft?.profile)
  const selected = data.profiles.find(p => p.id === profile)
  const canSave = ['api', 'api-empty', 'api-timeout'].includes(profile)
  if (data.projectId !== project.id) return <Notice>Project mismatch</Notice>
  return <>
    <PageTitle title="Execution" intro="Run reviewed checks on the local sample checkout. Refresh to see worker progress."/>
    <button className="secondary fit" disabled={locked} onClick={reload}>Refresh jobs</button>
    {write.error && <Notice>{write.error.message} · {label(write.error.problem.code ?? 'request_failed')}</Notice>}
    {data.profiles.length > 0 && <section className="panel stack">
      <h2>New run</h2>
      <div className="field"><label htmlFor="fixture">Local profile</label>
        <select id="fixture" value={profile} onChange={e => choose(e.target.value)}>
          <option value="">Choose a profile</option>
          {data.profiles.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select></div>
      {saved && <div className="stack">
        <p>Private draft · {saved.label}</p>
        {saved.id !== profile && <button className="secondary fit" disabled={locked}
          onClick={() => choose(saved.id)}>Use saved request</button>}
      </div>}
      {selected && saved?.id !== profile && <p>{selected.label}</p>}
      {selected && canSave && saved?.id !== profile && <div className="stack">
        <p className="help-text">Saving keeps the profile private to you in this project. It sends no request to the target.</p>
        <button className="secondary fit" disabled={locked}
          onClick={() => send({ action: 'save_draft', profile }, data.draft?.tag)}>
          {saved ? 'Replace API draft' : 'Save API draft'}
        </button>
      </div>}
      <div className="field"><label htmlFor="approved">Approved case</label>
        <select id="approved" value={version} onChange={e => select(e.target.value)}>
          <option value="">Choose a case</option>
          {data.cases.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select></div>
      {!data.cases.length && <p className="help-text">No eligible case. This fixture checks “Confirmation shows the order number”.</p>}
      <button className="primary fit" disabled={locked || !data.cases.some(c => c.id === version) || !data.profiles.some(p => p.id === profile)}
        onClick={() => send({ action: 'queue', profile, caseVersionId: version })}>Queue run</button>
    </section>}
    <h2>Job history</h2>
    {!data.jobs.length && <p>No jobs yet.</p>}
    {data.jobs.map(job => <section className="panel stack" key={job.id} style={{ overflowWrap: 'anywhere' }}>
      <h3>{job.title}</h3><span className="tag">{label(job.state)}</span>
      <small>{job.id}</small>
      {job.lines.map((line, i) => <p key={i}>{line}</p>)}
      {job.actions.includes('approve') && <label className="field">Review rationale
        <textarea maxLength={500} value={reasons[job.id] ?? ''} onChange={e => explain({...reasons, [job.id]:e.target.value})}/>
      </label>}
      {job.actions.map(action => <button key={action} className="secondary fit" disabled={locked || (job.actions.includes('approve') && !reasons[job.id]?.trim())}
        onClick={() => send({ action, jobId: job.id, reason: reasons[job.id] }, job.tag || undefined)}>{label(action)}</button>)}
      {job.pictures.map(id => picture === id ? <div key={id}>
        {image.resource ? <img style={{maxWidth:'100%'}} alt="Failed checkout step" src={'data:image/png;base64,' + image.resource.value.png}/> : image.fallback}
        <button className="secondary fit" onClick={() => show('')}>Close screenshot</button></div> :
        <button className="secondary fit" key={id} disabled={locked} onClick={() => show(id)}>View screenshot</button>)}
    </section>)}
  </>
}
