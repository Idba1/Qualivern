import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowLeft, ClipboardCheck, PlayCircle, X } from 'lucide-react'
import {
  caseCategories, type LibraryItem, type Project, type Resource, type Run, type RunOutcome, type RunPerson,
  type RunState, type RunStep, type RunSummary, type StepStatus,
} from './api'
import { label, Notice, PageTitle, useAccount, useList, useResource, useWrite } from './ui'
import { DefectTag, ReportDefect } from './Defects'

// M07 manual testing. Runs bind exact approved revisions to one tester. Blocked, skipped and unrecorded
// steps never count as passed. Status receipts exclude raw files and text.
const base = (project: Project) => '/projects/' + project.id
export const runStateLabel: Record<RunState, string> = { assigned: 'Assigned', in_progress: 'In progress', completed: 'Finished' }
export const runOutcomeLabel: Record<RunOutcome, string> = { passed: 'Passed', failed: 'Failed', incomplete: 'Incomplete' }
const outcomeTag: Record<RunOutcome, string> = { passed: 'outcome-clear', failed: 'outcome-blocked', incomplete: 'outcome-held' }
const statusLabel: Record<StepStatus, string> = { passed: 'Passed', failed: 'Failed', blocked: 'Blocked', skipped: 'Skipped' }
const statusTag: Record<StepStatus, string> = {
  passed: 'outcome-clear', failed: 'outcome-blocked', blocked: 'outcome-held', skipped: 'outcome-held',
}
const name = (person: RunPerson) => person.displayName ?? 'Former member'
const isTester = (project: Project) => project.roles.includes('tester')

function RunTag({ state, outcome }: { state: RunState; outcome: RunOutcome | null }) {
  return outcome ? <span className={'tag ' + outcomeTag[outcome]}>{runOutcomeLabel[outcome]}</span>
    : <span className="tag state-open">{runStateLabel[state]}</span>
}

export function RunList({ project }: { project: Project }) {
  const [state, setState] = useState('')
  const [mine, setMine] = useState(false)
  const params = new URLSearchParams({ sort: '-created_at' })
  if (state) params.set('state', state)
  if (mine) params.set('mine', 'true')
  return <>
    <PageTitle title="Manual runs" intro="Runs record actual results against approved case revisions. Finished runs stay readable."/>
    {isTester(project) ? <ManualLibrary project={project}/>
      : <p className="help">Only members with the tester role can assign or record runs.</p>}
    <section className="stack" aria-labelledby="runs-heading">
      <h2 id="runs-heading">Runs</h2>
      <div className="tools wrap">
        <select aria-label="Filter runs by state" value={state} onChange={e => setState(e.target.value)}>
          <option value="">All states</option>
          {(Object.keys(runStateLabel) as RunState[]).map(item => <option key={item} value={item}>{runStateLabel[item]}</option>)}
        </select>
        <label className="check"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)}/> Assigned to me</label>
      </div>
      <RunRows project={project} path={base(project) + '/runs?' + params.toString()} key={params.toString()}/>
    </section>
  </>
}

function RunRows({ project, path }: { project: Project; path: string }) {
  const { items, fallback, controls } = useList<RunSummary>(path)
  if (!items) return fallback
  if (!items.length) return <div className="panel empty"><PlayCircle/><h2>No runs</h2>
    <p>A tester assigns runs from the approved library.</p></div>
  return <>
    <ul className="trace-cases" aria-label="Manual runs">{items.map(run => <li key={run.id}>
      <div><Link to={base(project) + '/runs/' + run.id}><strong>{run.code}</strong></Link>
        <p className="help-text">{run.caseCount} {run.caseCount === 1 ? 'case' : 'cases'} · {name(run.assignee)}</p></div>
      <RunTag state={run.state} outcome={run.outcome}/>
    </li>)}</ul>
    {controls}
  </>
}

function ManualLibrary({ project }: { project: Project }) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const [category, setCategory] = useState('')
  const [assignment, setAssignment] = useState('')
  const [chosen, setChosen] = useState<Record<string, LibraryItem>>({})
  const [assignee, setAssignee] = useState('')
  const params = new URLSearchParams({ sort: 'created_at' })
  if (category) params.set('category', category)
  if (assignment) params.set('assignment', assignment)
  const { items, fallback, controls } = useList<LibraryItem>(base(project) + '/manual-library?' + params.toString())
  const testers = useResource<{ items: RunPerson[] }>(base(project) + '/testers')
  const create = useWrite<Run>(base(project) + '/manual-runs', 'POST')
  const selected = Object.values(chosen)
  async function assign() {
    const saved = await create.send({ assigneeId: assignee, caseVersionIds: selected.map(item => item.caseVersionId) })
    if (saved) navigate(base(project) + '/runs/' + saved.value.id)
  }
  const code = create.error?.problem.code
  return <section className="panel stack" aria-labelledby="library-heading">
    <h2 id="library-heading"><ClipboardCheck className="inline"/>Approved library</h2>
    <p className="help">Only case revisions approved on the current baseline appear here.</p>
    <div className="tools wrap">
      <select aria-label="Filter library by category" value={category} onChange={e => setCategory(e.target.value)}>
        <option value="">All categories</option>
        {caseCategories.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select>
      <select aria-label="Filter library by planned runs" value={assignment} onChange={e => setAssignment(e.target.value)}>
        <option value="">Planned or not</option>
        <option value="none">Not in an open run</option>
        <option value="open">In an open run</option>
      </select>
    </div>
    {!items ? fallback : !items.length ? <p>No approved case revisions match.</p> : <>
      <ul className="trace-cases" aria-label="Approved case revisions">{items.map(item => <li key={item.caseVersionId}>
        <div><label className="check">
          <input type="checkbox" checked={!!chosen[item.caseVersionId]} onChange={e => {
            const next = { ...chosen }
            if (e.target.checked) next[item.caseVersionId] = item
            else delete next[item.caseVersionId]
            setChosen(next); create.clear()
          }}/>
          <span><strong>{item.caseCode}</strong> · {item.title}</span>
        </label>
        <p className="help-text">{item.requirementCode} · revision {item.revision} · {label(item.category)}
          {item.openRuns > 0 && ` · in ${item.openRuns} open ${item.openRuns === 1 ? 'run' : 'runs'}`}</p></div>
      </li>)}</ul>
      {controls}
    </>}
    <div className="field"><label htmlFor="run-assignee">Tester</label>
      <select id="run-assignee" value={assignee} onChange={e => { setAssignee(e.target.value); create.clear() }}>
        <option value="" disabled>Choose a tester</option>
        {testers.resource?.value.items.map(person =>
          <option key={person.membershipId} value={person.membershipId}>{name(person)}</option>)}
      </select></div>
    {create.error && <Notice>{code === 'tester_not_independent'
      ? 'That tester wrote, reviewed or approved one of the chosen cases, so they cannot test it.'
      : code === 'case_not_approved' ? 'A chosen revision is no longer approved. Reload the library.'
      : code === 'assignee_not_tester' ? 'Choose an active member with the tester role.'
      : create.error.message}</Notice>}
    <div className="actions">
      <button type="button" className="primary" disabled={!selected.length || !assignee || create.busy || offline} onClick={assign}>
        <PlayCircle/>Assign run ({selected.length})</button>
      {selected.length > 0 && <button type="button" className="ghost" onClick={() => setChosen({})}><X/>Clear selection</button>}
    </div>
  </section>
}

export function RunDetail({ project, runId }: { project: Project; runId: string }) {
  const path = base(project) + '/runs/' + runId
  const { resource, fallback, refresh } = useResource<Run>(path)
  const [local, setLocal] = useState<Resource<Run>>()
  const current = local ?? resource
  if (!current) return fallback
  const run = current.value
  const update = (next: Resource<Run>) => setLocal(next)
  return <div className="stack">
    <Link className="back" to={base(project) + '/runs'}><ArrowLeft/>Manual runs</Link>
    <PageTitle title={run.code} intro={`Assigned to ${name(run.assignee)} by ${name(run.requestedBy)} on baseline ${run.baseline.sequence}.`}>
      <RunTag state={run.state} outcome={run.outcome}/>
    </PageTitle>
    {run.sourceAttempt && <p className="help" style={{overflowWrap:'anywhere'}}>Reproduce the failure from <Link to={base(project) + '/execution'}>attempt {run.sourceAttempt}</Link>. Record only what you observe.</p>}
    {run.scope && <p className="help">Regression run for <Link to={base(project) + '/regression/' + run.scope.id}>{run.scope.code}</Link>.</p>}
    {!run.baseline.current && run.state !== 'completed' &&
      <Notice>A newer baseline replaced this run's baseline. Steps can no longer be recorded.</Notice>}
    <dl className="trace-totals" aria-label="Run totals">
      {(['steps', 'passed', 'failed', 'blocked', 'skipped', 'unrecorded'] as const).map(key =>
        <div key={key}><dt>{key === 'steps' ? 'Steps' : label(key)}</dt><dd>{run.totals[key]}</dd></div>)}
    </dl>
    {run.summary && run.summary.unresolved.length > 0 && <section className="panel stack" aria-labelledby="unresolved-heading">
      <h2 id="unresolved-heading">Unresolved steps</h2>
      <ul>{run.summary.unresolved.map(item => <li key={item.runCaseId + item.stepId}>
        {item.caseCode} step {item.step}: {label(item.status)}</li>)}</ul>
    </section>}
    {run.viewer.canReassign && <Reassign project={project} path={path} current={current} onSaved={update}/>}
    {run.cases.map(entry => <section className="panel stack" key={entry.runCaseId} aria-labelledby={'case-' + entry.runCaseId}>
      <h2 id={'case-' + entry.runCaseId}>
        <Link to={base(project) + '/cases/' + entry.caseId}>{entry.caseCode}</Link> · {entry.title}</h2>
      <small>Revision {entry.revision}{!entry.approved && ' · no longer the approved revision'}</small>
      {entry.preconditions && <p><strong>Preconditions:</strong> {entry.preconditions}</p>}
      <ol className="stack">{entry.steps.map(step => <li key={step.stepId}>
        <RunStepView step={step}/>
        {step.result?.receipt ? <small>{step.result.receipt}</small> : run.evidence === 'status_receipt' &&
          run.viewer.canRecord && step.result && <Attach path={path} step={step} current={current} onSaved={update}/>}
        {step.defect ? <p className="help-text">Defect <Link to={base(project) + '/defects/' + step.defect.id}>{step.defect.code}</Link>
          {' '}<DefectTag state={step.defect.state}/></p>
          : run.viewer.canReport && isTester(project) && step.result?.status === 'failed' &&
            <ReportDefect project={project} stepResultId={step.result.id}/>}
        {run.viewer.canRecord && <RecordStep path={path} runCaseId={entry.runCaseId} step={step} onSaved={update}/>}
      </li>)}</ol>
    </section>)}
    <p className="help">Evidence files are disabled. Status receipts omit free text and expire after 24 hours.</p>
    {run.viewer.canRecord && <Finish path={path} current={current} onSaved={update} reload={() => { setLocal(undefined); refresh() }}/>}
  </div>
}

function Attach({path, step, current, onSaved}: {
  path: string; step: RunStep; current: Resource<Run>; onSaved: (next: Resource<Run>) => void
}) {
  const save = useWrite<Run>(path + '/artifacts', 'POST')
  const { offline } = useAccount()
  return <>
    <button className="secondary fit" disabled={save.busy || offline} onClick={async () => {
      const next = await save.send({resultId:step.result?.id, status:step.result?.status}, current.tag ?? undefined)
      if (next) onSaved(next)
    }}>Attach redacted status</button>
    {save.error && <Notice>{save.error.message}</Notice>}
  </>
}

function RunStepView({ step }: { step: RunStep }) {
  return <div className="stack">
    <div><strong>Step {step.ordinal}.</strong> {step.action}
      {step.testData.length > 0 && <small> · {step.testData.map(item => item.name + ' = ' + item.value).join(', ')}</small>}</div>
    <div><strong>Expected:</strong> {step.expected}</div>
    {step.result ? <div>
      <span className={'tag ' + statusTag[step.result.status]}>{statusLabel[step.result.status]}</span>
      {' '}{step.result.actual ? 'Actual: ' + step.result.actual : 'Reason: ' + step.result.reason}
      {step.attempts.length > 1 && <small> · attempt {step.result.attempt} of {step.attempts.length}</small>}
    </div> : <div><span className="tag state-open">Not recorded</span></div>}
  </div>
}

function RecordStep({ path, runCaseId, step, onSaved }: {
  path: string; runCaseId: string; step: RunStep; onSaved: (next: Resource<Run>) => void
}) {
  const { offline } = useAccount()
  const save = useWrite<Run>(path + '/step-results', 'POST')
  const [status, setStatus] = useState<StepStatus | ''>('')
  const [note, setNote] = useState('')
  const executed = status === 'passed' || status === 'failed'
  const id = 'step-' + step.stepId
  async function send() {
    const text = note.trim()
    const saved = await save.send({ runCaseId, stepId: step.stepId, status, actual: executed ? text : null, reason: executed ? null : text })
    if (saved) { setStatus(''); setNote(''); onSaved(saved) }
  }
  const code = save.error?.problem.code
  return <fieldset className="stack">
    <legend>{step.result ? 'Correct step ' + step.ordinal : 'Record step ' + step.ordinal}</legend>
    <div className="field"><label htmlFor={id + '-status'}>Result</label>
      <select id={id + '-status'} value={status} onChange={e => { setStatus(e.target.value as StepStatus); save.clear() }}>
        <option value="" disabled>Choose a result</option>
        {(Object.keys(statusLabel) as StepStatus[]).map(item => <option key={item} value={item}>{statusLabel[item]}</option>)}
      </select></div>
    {status && <div className="field"><label htmlFor={id + '-note'}>{executed ? 'Actual result' : 'Reason'}</label>
      <textarea id={id + '-note'} value={note} maxLength={4000} onChange={e => { setNote(e.target.value); save.clear() }}/></div>}
    {save.error && <Notice>{code === 'run_completed' ? 'This run is finished. Reload the page.'
      : code === 'baseline_superseded' ? 'A newer baseline replaced this run\'s baseline.'
      : code === 'not_assignee' ? 'Only the assigned tester can record steps.'
      : save.error.message}</Notice>}
    <button type="button" className="secondary fit" disabled={!status || !note.trim() || save.busy || offline} onClick={send}>
      Save result</button>
  </fieldset>
}

function Reassign({ project, path, current, onSaved }: {
  project: Project; path: string; current: Resource<Run>; onSaved: (next: Resource<Run>) => void
}) {
  const { offline } = useAccount()
  const testers = useResource<{ items: RunPerson[] }>(base(project) + '/testers')
  const save = useWrite<Run>(path + '/assignment')
  const [assignee, setAssignee] = useState('')
  const [stale, setStale] = useState(false)
  async function send() {
    const saved = await save.send({ assigneeId: assignee }, current.tag ?? undefined, () => setStale(true))
    if (saved) { setAssignee(''); onSaved(saved) }
  }
  const code = save.error?.problem.code
  return <section className="panel stack" aria-labelledby="reassign-heading">
    <h2 id="reassign-heading">Reassign</h2>
    <p className="help">A run can move to another tester until its first step is recorded.</p>
    <div className="field"><label htmlFor="reassign-tester">New tester</label>
      <select id="reassign-tester" value={assignee} onChange={e => { setAssignee(e.target.value); save.clear() }}>
        <option value="" disabled>Choose a tester</option>
        {testers.resource?.value.items.filter(person => person.membershipId !== current.value.assignee.membershipId)
          .map(person => <option key={person.membershipId} value={person.membershipId}>{name(person)}</option>)}
      </select></div>
    {(stale || code === 'run_started') && <Notice>The run changed or has started. Reload the page.</Notice>}
    {save.error && !stale && code !== 'run_started' && <Notice>{code === 'tester_not_independent'
      ? 'That tester wrote, reviewed or approved one of these cases, so they cannot test it.' : save.error.message}</Notice>}
    <button type="button" className="secondary fit" disabled={!assignee || save.busy || offline} onClick={send}>Reassign run</button>
  </section>
}

function Finish({ path, current, onSaved, reload }: {
  path: string; current: Resource<Run>; onSaved: (next: Resource<Run>) => void; reload: () => void
}) {
  const { offline } = useAccount()
  const save = useWrite<Run>(path + '/completions', 'POST')
  const [stale, setStale] = useState(false)
  const totals = current.value.totals
  async function send() {
    const saved = await save.send({}, current.tag ?? undefined, () => setStale(true))
    if (saved) onSaved(saved)
  }
  return <section className="panel stack" aria-labelledby="finish-heading">
    <h2 id="finish-heading">Finish run</h2>
    <p className="help">{totals.failed ? 'A failed step fails the run.'
      : totals.blocked + totals.skipped + totals.unrecorded ? 'Blocked, skipped or unrecorded steps make the run incomplete, never passed.'
      : 'Every step passed.'}</p>
    {stale && <div className="stack"><Notice>The run changed since you opened it.</Notice>
      <button type="button" className="secondary fit" onClick={reload}>Reload run</button></div>}
    {save.error && !stale && <Notice>{save.error.message}</Notice>}
    <button type="button" className="primary fit" disabled={save.busy || offline} onClick={send}>Finish run</button>
  </section>
}
