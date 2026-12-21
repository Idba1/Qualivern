import { useState } from 'react'
import { Link } from 'react-router'
import { ArrowLeft, GitCompare, Scale } from 'lucide-react'
import type { BaselineImpact, Impact, ImpactOutcome, ImpactState, ImpactTruth, Project, Resource } from './api'
import { label, Notice, PageTitle, useAccount, useResource, useWrite } from './ui'

const base = (project: Project) => '/projects/' + project.id
export const outcomeLabel: Record<ImpactOutcome, string> = {
  equivalent: 'Unchanged', changed: 'Changed', indeterminate: 'Needs interpretation', removed: 'Support removed',
  unmapped: 'Needs reconciliation',
}
const outcomeTag: Record<ImpactOutcome, string> = {
  equivalent: 'state-answered', changed: 'outcome-blocked', indeterminate: 'outcome-held', removed: 'outcome-blocked',
  unmapped: 'state-open',
}
const stateLabel: Record<ImpactState, string> = {
  compared: 'Compared automatically', needs_reconciliation: 'Awaiting an independent reviewer',
  clarification_requested: 'Clarification requested', reconciled: 'Reconciled by an independent reviewer',
}
const classLabel: Record<string, string> = {
  structural: 'Structural blocker', unsupported: 'Unsupported', contradicted: 'Contradicted', held: 'Held',
  supported: 'Supported',
}
const reasonLabel: Record<string, string> = {
  rule_agrees: 'the confirmed rule gives this outcome', rule_contradicts: 'the confirmed rule gives a different outcome',
  verbatim_criterion: 'restates the acceptance criterion', one_way_rule: 'the rule states no outcome otherwise',
  rule_not_confirmed: 'no confirmed rule', not_representable: 'no checkable claim', unit_mismatch: 'different unit',
  conflicting_sources: 'cited rules disagree', value_not_in_source: 'a value has no source',
  no_alternative_outcome: 'the rule states no alternative outcome', citation_mismatch: 'cited text changed',
  missing_source: 'no cited clause', stale_source: 'cites a replaced revision', input_mismatch: 'test data differs from the claim',
  invalid_claim: 'the claimed value is not a number', missing_expected: 'no expected result',
}
const truth = (value: ImpactTruth | null) => value
  ? `${classLabel[value.class] ?? value.class}: ${reasonLabel[value.reason] ?? label(value.reason).toLowerCase()}` : 'Not compared'

/** FR-M06.03 and FR-M06.04: every comparison made when this baseline replaced the previous one. */
export function BaselineImpactView({ project, baselineId }: { project: Project; baselineId: string }) {
  const { resource, fallback } = useResource<BaselineImpact>(base(project) + '/baselines/' + baselineId + '/impact')
  if (!resource) return fallback
  const data = resource.value
  const t = data.totals
  return <div className="stack">
    <Link className="back" to={base(project) + '/trace'}><ArrowLeft/>Back to traceability</Link>
    <PageTitle title={'Impact of baseline ' + data.baseline.sequence}
      intro="Each expected result of a case left on the replaced revision, checked again for the same input. Nothing here
        approves a case. Affected cases need a rebase, fresh validation and fresh independent review."/>
    {!data.baseline.current && <Notice>This baseline has been superseded. Its comparisons are history and cannot be reconciled.</Notice>}
    <dl className="trace-totals" aria-label="Impact totals">
      {([['Unchanged', t.equivalent], ['Changed', t.changed], ['Needs interpretation', t.indeterminate],
        ['Support removed', t.removed], ['Needs reconciliation', t.unmapped], ['Clarification requested', t.clarificationRequested]] as const)
        .map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
    </dl>
    {data.items.length === 0 ? <p>No case was left on the replaced revision, so nothing needed comparing.</p>
      : <ul className="trace-cases" aria-label="Comparisons">{data.items.map(item => <li key={item.id}>
        <div><Link to={base(project) + '/impact/' + item.id}>{item.caseCode} step {item.step} · {item.caseTitle}</Link>
          <small> {item.requirementCode} revision {item.oldRevision} to {item.newRevision}</small>
          <p className="help-text">Before: {truth(item.prior)}. After: {truth(item.current)}. {stateLabel[item.state]}.</p></div>
        <span className={'tag ' + outcomeTag[item.outcome]}>{outcomeLabel[item.outcome]}</span>
      </li>)}</ul>}
  </div>
}

/** FR-M06.04 and FR-M06.05: comparison evidence, clause links and reviewer reconciliation. */
export function ImpactDetail({ project, impactId }: { project: Project; impactId: string }) {
  const path = base(project) + '/impact/' + impactId
  const { resource, fallback } = useResource<Impact>(path)
  const [local, setLocal] = useState<Impact>()
  if (!resource) return fallback
  const value = local ?? resource.value
  return <div className="stack">
    <Link className="back" to={base(project) + '/baselines/' + value.baselineId + '/impact'}><ArrowLeft/>Back to baseline impact</Link>
    <PageTitle title={`${value.caseCode} step ${value.step}`}
      intro={`${value.requirementCode} revision ${value.oldRevision} replaced by revision ${value.newRevision}. Compared by ${value.method} without a model.`}/>
    <section className="panel stack" aria-labelledby="impact-outcome">
      <h2 id="impact-outcome"><GitCompare className="inline"/>Comparison</h2>
      <p className="status"><span className={'tag ' + outcomeTag[value.outcome]}>{outcomeLabel[value.outcome]}</span>
        {stateLabel[value.state]}</p>
      {value.evidence.expected && <p>Expected result: {value.evidence.expected}</p>}
      {value.evidence.input?.value && <p className="answer">Same input in both: {value.evidence.input.value} {value.evidence.input.unit}</p>}
      <p>Before, under revision {value.oldRevision}: {truth(value.prior)}</p>
      <p>After, under revision {value.newRevision}: {truth(value.current)}</p>
      <h3>Clause links</h3>
      {/* A reviewer mapping supersedes the activation's unmapped link for the same old clause. */}
      <ol className="questions">{value.links.filter(item => item.relation !== 'unmapped' || !value.links.some(other =>
        other.reconciliationId && other.oldClauseId === item.oldClauseId)).map((item, index) => <li key={index} className="question">
        <div className="question-head"><strong>{label(item.relation)}</strong>
          {item.reconciliationId && <span className="tag">Reviewer mapping</span>}</div>
        <p>Before: {item.oldText ?? 'Unavailable'}</p>
        <p className="answer">After: {item.newText ?? (item.relation === 'removed' ? 'No replacement clause' : 'Not mapped yet')}</p>
      </li>)}</ol>
      <p className="help">The case stays ineligible until the author rebases it and it passes validation and independent review again.</p>
    </section>
    {value.reconciliations.length > 0 && <section className="panel stack" aria-labelledby="impact-history">
      <h2 id="impact-history">Reconciliation history</h2>
      <ol className="history">{value.reconciliations.map(item => <li key={item.id}>
        <span className="answer">{item.decision === 'map' ? 'Mapped' : 'Clarification requested'} by {item.reviewerName ?? 'a reviewer'}
          {item.disposition && ` · ${label(item.disposition)}`} · {item.reason}
          <small>{new Date(item.createdAt).toLocaleString()}</small></span>
      </li>)}</ol>
    </section>}
    {value.canReconcile && <Reconcile project={project} value={value} path={path} onSaved={next => setLocal(next.value)}/>}
  </div>
}

function Reconcile({ project, value, path, onSaved }: {
  project: Project; value: Impact; path: string; onSaved: (next: Resource<Impact>) => void
}) {
  const { offline } = useAccount()
  const save = useWrite<Impact>(path + '/reconciliations', 'POST')
  const { resource } = useResource<BaselineImpact>(base(project) + '/baselines/' + value.baselineId + '/impact')
  const clauses = resource?.value.requirements.find(item => item.requirementId === value.requirementId)?.clauses ?? []
  const pending = value.links.filter(item => item.relation === 'unmapped' && !item.reconciliationId)
  const [targets, setTargets] = useState<Record<string, string>>({})
  const [reason, setReason] = useState('')
  const complete = pending.every(item => targets[item.oldClauseId] !== undefined)
  async function send(decision: 'map' | 'clarify') {
    const mappings = decision === 'map'
      ? pending.map(item => ({ oldClauseId: item.oldClauseId, newClauseId: targets[item.oldClauseId] || null })) : []
    const saved = await save.send({ decision, mappings, reason: reason.trim() })
    if (saved) onSaved(saved)
  }
  const code = save.error?.problem.code
  return <section className="panel stack" aria-labelledby="reconcile-heading">
    <h2 id="reconcile-heading"><Scale className="inline"/>Reconcile</h2>
    <p className="help">Name the clause in revision {value.newRevision} that replaces each changed clause, or record that it has
      none. The outcome is recomputed for the same input. This never approves the case.</p>
    {pending.map(item => <div className="field" key={item.oldClauseId}>
      <label htmlFor={'map-' + item.oldClauseId}>Replacement for: {item.oldText}</label>
      <select id={'map-' + item.oldClauseId} value={targets[item.oldClauseId] ?? 'choose'}
        onChange={e => setTargets({ ...targets, [item.oldClauseId]: e.target.value })}>
        <option value="choose" disabled>Choose a clause</option>
        {clauses.map(clause => <option key={clause.id} value={clause.id}>Clause {clause.ordinal}: {clause.text}</option>)}
        <option value="">No replacement (support removed)</option>
      </select></div>)}
    <div className="field"><label htmlFor="reconcile-reason">Reason</label>
      <textarea id="reconcile-reason" value={reason} maxLength={2000} onChange={e => { setReason(e.target.value); save.clear() }}/></div>
    {save.error && <Notice>{code === 'baseline_superseded' ? 'A newer baseline replaced this one. Reload the page.'
      : code === 'already_reconciled' ? 'Another reviewer has already reconciled this comparison. Reload the page.'
      : code === 'self_review' ? 'You contributed to this requirement or case, so you cannot reconcile it.'
      : save.error.message}</Notice>}
    <div className="actions">
      <button className="primary" disabled={save.busy || offline || !reason.trim() || !complete} onClick={() => send('map')}>
        Save mapping</button>
      <button className="secondary" disabled={save.busy || offline || !reason.trim()} onClick={() => send('clarify')}>
        Request clarification</button>
    </div>
  </section>
}
