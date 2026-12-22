import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowLeft, Bug } from 'lucide-react'
import {
  priorities, severities, type Defect, type DefectInput, type DefectState, type DefectSummary, type Project,
  type Resource, type Severity,
} from './api'
import { label, Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'

// M09 defect reports. A draft always cites one failed step result. The author confirms or withdraws it.
// AI wording stays disabled until D3. Evidence files wait for D4.
const base = (project: Project) => '/projects/' + project.id
export const defectStateLabel: Record<DefectState, string> = { draft: 'Draft', confirmed: 'Confirmed', withdrawn: 'Withdrawn' }
const stateTag: Record<DefectState, string> = { draft: 'state-open', confirmed: 'outcome-blocked', withdrawn: 'outcome-held' }
const blockerLabel = {
  source_changed: 'A later attempt replaced this failure. Record the failure again before reporting it.',
  baseline_superseded: 'A newer baseline replaced the run\'s baseline. Retest on the current baseline.',
}

export function DefectTag({ state }: { state: DefectState }) {
  return <span className={'tag ' + stateTag[state]}>{defectStateLabel[state]}</span>
}

export function DefectList({ project }: { project: Project }) {
  const [state, setState] = useState('')
  const [severity, setSeverity] = useState('')
  const params = new URLSearchParams({ sort: '-created_at' })
  if (state) params.set('state', state)
  if (severity) params.set('severity', severity)
  const { items, total, fallback, controls } = useList<DefectSummary>(base(project) + '/defects?' + params.toString())
  return <>
    <PageTitle title="Defects" intro="Reports drafted from failed manual steps. Only a tester's confirmation files a defect."/>
    <div className="tools wrap">
      <select aria-label="Filter defects by state" value={state} onChange={e => setState(e.target.value)}>
        <option value="">All states</option>
        {(Object.keys(defectStateLabel) as DefectState[]).map(item => <option key={item} value={item}>{defectStateLabel[item]}</option>)}
      </select>
      <select aria-label="Filter defects by severity" value={severity} onChange={e => setSeverity(e.target.value)}>
        <option value="">All severities</option>
        {severities.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select>
    </div>
    {!items ? fallback : !items.length ? <div className="panel empty"><Bug/><h2>No defects</h2>
      <p>Testers report defects from failed steps in their runs.</p></div> : <>
      <p className="help-text">{total} {total === 1 ? 'defect' : 'defects'}</p>
      <ul className="trace-cases" aria-label="Defects">{items.map(item => <li key={item.id}>
        <div><Link to={base(project) + '/defects/' + item.id}><strong>{item.code}</strong></Link> · {item.summary}
          <p className="help-text">{item.caseCode} step {item.step}
            {item.severity && ' · ' + label(item.severity)}{item.priority && ' · ' + label(item.priority) + ' priority'}</p></div>
        <DefectTag state={item.state}/>
      </li>)}</ul>
      {controls}
    </>}
  </>
}

export function DefectDetail({ project, defectId }: { project: Project; defectId: string }) {
  const path = base(project) + '/defects/' + defectId
  const { resource, fallback, refresh } = useResource<Defect>(path)
  const [local, setLocal] = useState<Resource<Defect>>()
  const current = local ?? resource
  if (!current) return fallback
  const defect = current.value
  const source = defect.source
  const reload = () => { setLocal(undefined); refresh() }
  return <div className="stack">
    <Link className="back" to={base(project) + '/defects'}><ArrowLeft/>Defects</Link>
    <PageTitle title={defect.code} intro={defect.summary}><DefectTag state={defect.state}/></PageTitle>
    <section className="panel stack" aria-labelledby="source-heading">
      <h2 id="source-heading">Source failure</h2>
      <p><Link to={base(project) + '/runs/' + source.runId}>{source.runCode}</Link> · <Link
        to={base(project) + '/cases/' + source.caseId}>{source.caseCode}</Link> revision {source.revision}, step {source.step},
        attempt {source.attempt}</p>
      <p className="help-text">Recorded actual result: {source.actual}</p>
      {defect.blockers.map(item => <Notice key={item}>{blockerLabel[item]}</Notice>)}
    </section>
    {defect.viewer.canEdit
      ? <DefectEditor key={current.tag} path={path} current={current} onSaved={setLocal} reload={reload}/>
      : <DefectView defect={defect}/>}
    <p className="help">Suggested wording is disabled until AI use is approved. {defect.evidence === 'verified' ? 'Source status receipt verified.' : defect.evidence === 'unavailable' ? 'Source receipt unavailable.' : 'No status receipt attached.'}</p>
  </div>
}

function DefectView({ defect }: { defect: Defect }) {
  return <section className="panel stack" aria-labelledby="report-heading">
    <h2 id="report-heading">Report</h2>
    <dl className="stack">
      <div><dt>Steps to reproduce</dt><dd className="prose">{defect.reproduction}</dd></div>
      <div><dt>Expected</dt><dd>{defect.expected}</dd></div>
      <div><dt>Actual</dt><dd>{defect.actual}</dd></div>
      <div><dt>Severity</dt><dd>{defect.severity ? label(defect.severity) : 'Not set'}</dd></div>
      <div><dt>Priority</dt><dd>{defect.priority ? label(defect.priority) : 'Not set'}</dd></div>
      <div><dt>Author</dt><dd>{defect.author.displayName ?? 'Former member'}</dd></div>
      {defect.confirmedBy && <div><dt>Confirmed by</dt><dd>{defect.confirmedBy.displayName ?? 'Former member'}</dd></div>}
      {defect.withdrawnBy && <div><dt>Withdrawn by</dt><dd>{defect.withdrawnBy.displayName ?? 'Former member'}</dd></div>}
    </dl>
  </section>
}

function DefectEditor({ path, current, onSaved, reload }: {
  path: string; current: Resource<Defect>; onSaved: (next: Resource<Defect>) => void; reload: () => void
}) {
  const { offline } = useAccount()
  const defect = current.value
  const initial: DefectInput = { summary: defect.summary, reproduction: defect.reproduction, expected: defect.expected,
    actual: defect.actual, severity: defect.severity, priority: defect.priority }
  const [draft, setDraft] = useState(initial)
  const [stale, setStale] = useState(false)
  const dirty = JSON.stringify(draft) !== JSON.stringify(initial)
  useDraft(dirty)
  const save = useWrite<Defect>(path)
  const confirm = useWrite<Defect>(path + '/confirmations', 'POST')
  const withdraw = useWrite<Defect>(path + '/withdrawals', 'POST')
  const valid = draft.summary.trim() && draft.reproduction.trim() && draft.expected.trim() && draft.actual.trim()
  const busy = save.busy || confirm.busy || withdraw.busy || offline
  const conflict = () => setStale(true)
  const set = (change: Partial<DefectInput>) => { setDraft({ ...draft, ...change }); save.clear(); confirm.clear() }
  async function act(write: typeof save, body: unknown) {
    const saved = await write.send(body, current.tag ?? undefined, conflict)
    if (saved) onSaved(saved)
  }
  const error = save.error ?? confirm.error ?? withdraw.error
  const code = error?.problem.code
  const field = (id: keyof DefectInput, title: string, long = false) => <div className="field">
    <label htmlFor={'defect-' + id}>{title}</label>
    {long ? <textarea id={'defect-' + id} value={draft[id] ?? ''} maxLength={4000} onChange={e => set({ [id]: e.target.value })}/>
      : <input id={'defect-' + id} value={draft[id] ?? ''} maxLength={200} onChange={e => set({ [id]: e.target.value })}/>}
  </div>
  return <section className="panel stack" aria-labelledby="edit-heading">
    <h2 id="edit-heading">Draft report</h2>
    {field('summary', 'Summary')}
    {field('reproduction', 'Steps to reproduce', true)}
    {field('expected', 'Expected', true)}
    {field('actual', 'Actual', true)}
    <div className="field"><label htmlFor="defect-severity">Severity</label>
      <select id="defect-severity" value={draft.severity ?? ''} onChange={e => set({ severity: (e.target.value || null) as Severity | null })}>
        <option value="">Not set</option>
        {severities.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select></div>
    <div className="field"><label htmlFor="defect-priority">Priority</label>
      <select id="defect-priority" value={draft.priority ?? ''}
        onChange={e => set({ priority: (e.target.value || null) as DefectInput['priority'] })}>
        <option value="">Not set</option>
        {priorities.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select></div>
    {stale && <div className="stack"><Notice>The report changed since you opened it.</Notice>
      <button type="button" className="secondary fit" onClick={reload}>Reload report</button></div>}
    {error && !stale && <Notice>{code === 'defect_incomplete' ? 'Set severity and priority before confirming.'
      : code === 'source_changed' ? blockerLabel.source_changed
      : code === 'baseline_superseded' ? blockerLabel.baseline_superseded : error.message}</Notice>}
    {!dirty && defect.missing.length > 0 && <p className="help">Set {defect.missing.join(' and ')} to confirm.</p>}
    {dirty && <p className="help">Save your changes before confirming.</p>}
    <div className="actions">
      <button type="button" className="secondary" disabled={!dirty || !valid || busy}
        onClick={() => act(save, { ...draft, summary: draft.summary.trim() })}>Save draft</button>
      <button type="button" className="primary" disabled={dirty || !defect.viewer.canConfirm || busy}
        onClick={() => act(confirm, {})}>Confirm defect</button>
      <button type="button" className="ghost" disabled={busy} onClick={() => act(withdraw, {})}>Withdraw</button>
    </div>
  </section>
}

export function ReportDefect({ project, stepResultId }: { project: Project; stepResultId: string }) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const report = useWrite<Defect>(base(project) + '/defects', 'POST')
  async function send() {
    const saved = await report.send({ stepResultId })
    if (saved) navigate(base(project) + '/defects/' + saved.value.id)
  }
  return <div className="stack">
    {report.error && <Notice>{report.error.problem.code === 'defect_exists' ? 'A defect already cites this failure. Reload the run.'
      : report.error.message}</Notice>}
    <button type="button" className="secondary fit" disabled={report.busy || offline} onClick={send}><Bug/>Report defect</button>
  </div>
}
