import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowLeft, Repeat } from 'lucide-react'
import type {
  Project, RegressionCandidates, RegressionChange, RegressionScope, RegressionScopeSummary, Run, RunPerson,
} from './api'
import { runOutcomeLabel } from './Runs'
import { Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'

// M12 regression on the manual channel. An independent reviewer freezes which approved revisions to rerun
// after a baseline change. Testers run exactly that scope. Comparison reads observed runs only.
const base = (project: Project) => '/projects/' + project.id
const reasonLabel = { requirement_added: 'New requirement', requirement_changed: 'Requirement changed',
  outcome_changed: 'Expected outcome changed' }
const changeLabel: Record<RegressionChange, string> = { unobserved: 'Not run yet', new: 'No earlier result',
  regressed: 'Regressed', fixed: 'Fixed', same: 'Same as before', changed: 'Changed' }
const changeTag: Record<RegressionChange, string> = { unobserved: 'state-open', new: 'state-open', regressed: 'outcome-blocked',
  fixed: 'outcome-clear', same: 'outcome-held', changed: 'outcome-held' }

export function RegressionList({ project }: { project: Project }) {
  const { items, fallback, controls } = useList<RegressionScopeSummary>(base(project) + '/regression-scopes?sort=-created_at')
  return <>
    <PageTitle title="Regression" intro="Rerun approved cases affected by the latest baseline change. Selections never count as passes."/>
    <ScopeBuilder project={project}/>
    <section className="stack" aria-labelledby="scopes-heading">
      <h2 id="scopes-heading">Frozen scopes</h2>
      {!items ? fallback : !items.length ? <div className="panel empty"><Repeat/><h2>No scopes</h2>
        <p>An independent reviewer freezes a scope after a baseline change.</p></div> : <>
        <ul className="trace-cases" aria-label="Regression scopes">{items.map(scope => <li key={scope.id}>
          <div><Link to={base(project) + '/regression/' + scope.id}><strong>{scope.code}</strong></Link> · {scope.rationale}
            <p className="help-text">{scope.included} {scope.included === 1 ? 'case' : 'cases'}</p></div>
          <span className={'tag ' + (scope.current ? 'state-open' : 'outcome-held')}>{scope.current ? 'Current' : 'Invalidated'}</span>
        </li>)}</ul>
        {controls}
      </>}
    </section>
  </>
}

type Choice = { decision: 'included' | 'excluded' | ''; reason: string }

function ScopeBuilder({ project }: { project: Project }) {
  const { resource, fallback } = useResource<RegressionCandidates>(base(project) + '/regression-candidates')
  if (!resource) return fallback
  const data = resource.value
  return <section className="panel stack" aria-labelledby="candidates-heading">
    <h2 id="candidates-heading">Candidates on baseline {data.baseline.sequence}</h2>
    <p className="help">{data.changedRequirements} {data.changedRequirements === 1 ? 'requirement' : 'requirements'} changed.
      Affected cases are ranked by how many expected outcomes changed.</p>
    {data.unresolved.length > 0 && <Notice>Not approved on this baseline, so they cannot run: {data.unresolved.map(item => item.caseCode).join(', ')}.</Notice>}
    {data.viewer.canSelect ? <SelectionForm key={resource.tag} project={project} data={data}/> : <>
      <ul className="trace-cases" aria-label="Affected cases">{data.affected.map(item => <li key={item.caseVersionId}>
        <div><strong>{item.rank}. {item.caseCode}</strong> · {item.title}
          <p className="help-text">{item.reasons.map(reason => reasonLabel[reason]).join(' · ')}</p></div></li>)}</ul>
      <p className="help">Only an independent reviewer who did not write the changed requirements can freeze a scope.</p>
    </>}
  </section>
}

function SelectionForm({ project, data }: { project: Project; data: RegressionCandidates }) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const [rationale, setRationale] = useState('')
  const [choices, setChoices] = useState<Record<string, Choice>>(() => Object.fromEntries([
    ...data.affected.map(item => [item.caseVersionId, { decision: 'included', reason: '' }]),
    ...data.unaffected.map(item => [item.caseVersionId, { decision: '', reason: '' }]),
  ]))
  const create = useWrite<RegressionScope>(base(project) + '/regression-scopes', 'POST')
  const dirty = rationale.trim() !== '' || Object.values(choices).some(choice => choice.reason)
  const release = useDraft(dirty)
  const affected = new Set(data.affected.map(item => item.caseVersionId))
  const set = (id: string, change: Partial<Choice>) => { setChoices({ ...choices, [id]: { ...choices[id]!, ...change } }); create.clear() }
  const needsReason = (id: string, choice: Choice) => choice.decision === 'excluded' || (choice.decision === 'included' && !affected.has(id))
  const entries = Object.entries(choices)
  const included = entries.filter(([, choice]) => choice.decision === 'included')
  const valid = rationale.trim() && included.length > 0 && entries.every(([id, choice]) => !needsReason(id, choice) || choice.reason.trim())
  async function send() {
    const pick = (decision: string) => entries.filter(([, choice]) => choice.decision === decision)
      .map(([id, choice]) => ({ caseVersionId: id, reason: needsReason(id, choice) ? choice.reason.trim() : null }))
    const saved = await create.send({ rationale: rationale.trim(), included: pick('included'), excluded: pick('excluded') })
    if (saved) { release(); navigate(base(project) + '/regression/' + saved.value.id) }
  }
  const row = (id: string, title: string, detail: string, impact: boolean) => {
    const choice = choices[id]!
    return <li key={id} className="stack">
      <div><strong>{title}</strong><p className="help-text">{detail}</p></div>
      <div className="field"><label htmlFor={'choice-' + id}>Decision for {title.split(' ')[0]}</label>
        <select id={'choice-' + id} value={choice.decision} onChange={e => set(id, { decision: e.target.value as Choice['decision'] })}>
          {!impact && <option value="">Not selected</option>}
          <option value="included">Include</option>
          {impact && <option value="excluded">Exclude</option>}
        </select></div>
      {needsReason(id, choice) && <div className="field"><label htmlFor={'reason-' + id}>Reason for {title.split(' ')[0]}</label>
        <input id={'reason-' + id} value={choice.reason} maxLength={2000} onChange={e => set(id, { reason: e.target.value })}/></div>}
    </li>
  }
  return <div className="stack">
    <h3>Affected</h3>
    {data.affected.length ? <ul className="trace-cases" aria-label="Affected cases">{data.affected.map(item =>
      row(item.caseVersionId, `${item.caseCode} · ${item.title}`, `Rank ${item.rank} · ` +
        item.reasons.map(reason => reasonLabel[reason]).join(' · '), true))}</ul> : <p>No approved case is affected.</p>}
    {data.unaffected.length > 0 && <><h3>Unaffected, add with a reason</h3>
      <ul className="trace-cases" aria-label="Unaffected cases">{data.unaffected.map(item =>
        row(item.caseVersionId, `${item.caseCode} · ${item.title}`, item.requirementCode, false))}</ul></>}
    <div className="field"><label htmlFor="scope-rationale">Rationale</label>
      <textarea id="scope-rationale" value={rationale} maxLength={2000} onChange={e => { setRationale(e.target.value); create.clear() }}/></div>
    {create.error && <Notice>{create.error.problem.code === 'selection_incomplete'
      ? 'Include or exclude every affected case.' : create.error.message}</Notice>}
    <button type="button" className="primary fit" disabled={!valid || create.busy || offline} onClick={send}>
      Freeze scope ({included.length})</button>
  </div>
}

export function ScopeDetail({ project, scopeId }: { project: Project; scopeId: string }) {
  const { resource, fallback } = useResource<RegressionScope>(base(project) + '/regression-scopes/' + scopeId)
  if (!resource) return fallback
  const scope = resource.value
  const totals = scope.comparison.totals
  const comparison = new Map(scope.comparison.items.map(item => [item.caseId, item]))
  return <div className="stack">
    <Link className="back" to={base(project) + '/regression'}><ArrowLeft/>Regression</Link>
    <PageTitle title={scope.code} intro={scope.rationale}>
      <span className={'tag ' + (scope.baseline.current ? 'state-open' : 'outcome-held')}>{scope.baseline.current ? 'Current' : 'Invalidated'}</span>
    </PageTitle>
    <p className="help">Frozen by {scope.reviewer.displayName ?? 'former member'} on baseline {scope.baseline.sequence}.
      {!scope.baseline.current && ' A newer baseline replaced it, so it can no longer run.'}</p>
    <dl className="trace-totals" aria-label="Comparison totals">
      {(['included', 'observed', 'passed', 'failed', 'incomplete', 'unobserved', 'regressed', 'fixed'] as const).map(key =>
        <div key={key}><dt>{key[0]!.toUpperCase() + key.slice(1)}</dt><dd>{totals[key]}</dd></div>)}
    </dl>
    <section className="panel stack" aria-labelledby="selection-heading">
      <h2 id="selection-heading">Selection</h2>
      <ul className="trace-cases" aria-label="Scope cases">{scope.items.map(item => {
        const row = comparison.get(item.caseId)
        return <li key={item.caseId}>
          <div><Link to={base(project) + '/cases/' + item.caseId}><strong>{item.caseCode}</strong></Link> · {item.title} (revision {item.revision})
            <p className="help-text">{item.decision === 'excluded' ? 'Excluded' : item.basis === 'impact' ? `Affected, rank ${item.rank}` : 'Added'}
              {item.reason && ' · ' + item.reason}
              {row?.previous && ` · before: ${runOutcomeLabel[row.previous.outcome].toLowerCase()} in ${row.previous.runCode}`}
              {row?.current && ` · now: ${runOutcomeLabel[row.current.outcome].toLowerCase()} in ${row.current.runCode}`}</p></div>
          {row && <span className={'tag ' + changeTag[row.change]}>{changeLabel[row.change]}</span>}
        </li>
      })}</ul>
    </section>
    {scope.runs.length > 0 && <section className="panel stack" aria-labelledby="scope-runs-heading">
      <h2 id="scope-runs-heading">Runs</h2>
      <ul>{scope.runs.map(run => <li key={run.id}><Link to={base(project) + '/runs/' + run.id}>{run.code}</Link>
        {' · '}{run.outcome ? runOutcomeLabel[run.outcome] : 'not finished'}</li>)}</ul>
    </section>}
    {scope.viewer.canRun && <RunScope project={project} scope={scope}/>}
  </div>
}

function RunScope({ project, scope }: { project: Project; scope: RegressionScope }) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const testers = useResource<{ items: RunPerson[] }>(base(project) + '/testers')
  const [assignee, setAssignee] = useState('')
  const create = useWrite<Run>(base(project) + '/manual-runs', 'POST')
  async function send() {
    const versions = scope.items.filter(item => item.decision === 'included').map(item => item.caseVersionId)
    const saved = await create.send({ assigneeId: assignee, caseVersionIds: versions, scopeId: scope.id })
    if (saved) navigate(base(project) + '/runs/' + saved.value.id)
  }
  const code = create.error?.problem.code
  return <section className="panel stack" aria-labelledby="run-scope-heading">
    <h2 id="run-scope-heading">Run this scope</h2>
    <div className="field"><label htmlFor="scope-tester">Tester</label>
      <select id="scope-tester" value={assignee} onChange={e => { setAssignee(e.target.value); create.clear() }}>
        <option value="" disabled>Choose a tester</option>
        {testers.resource?.value.items.map(person =>
          <option key={person.membershipId} value={person.membershipId}>{person.displayName ?? 'Former member'}</option>)}
      </select></div>
    {create.error && <Notice>{code === 'tester_not_independent'
      ? 'That tester wrote, reviewed or approved one of these cases, so they cannot test it.'
      : code === 'case_not_approved' ? 'A case in this scope is no longer approved.'
      : code === 'scope_invalidated' ? 'A newer baseline replaced this scope.' : create.error.message}</Notice>}
    <button type="button" className="primary fit" disabled={!assignee || create.busy || offline} onClick={send}>Create regression run</button>
  </section>
}
