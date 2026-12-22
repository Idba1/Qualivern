import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Download } from 'lucide-react'
import type { Project, Trace, TraceState } from './api'
import { label, Notice, PageTitle, useResource } from './ui'

const base = (project: Project) => '/projects/' + project.id
const stateLabel: Record<TraceState, string> = {
  approved: 'Approved', blocked: 'Blocked', stale: 'Stale', pending: 'Pending',
}
const reasonLabel: Record<string, string> = {
  independent_approval: 'Approved by an independent reviewer on the current baseline.',
  reconciliation_required: 'Cites a changed clause. An independent reviewer must reconcile it before the case can be rebased.',
  source_not_in_baseline: 'Cites a revision that is not in this baseline. Needs fresh validation and review.',
  not_validated: 'Not validated yet.',
  validation_outdated: 'The latest validation no longer matches the case, its source or its rules.',
  validation_blocked: 'Validation found a blocking issue.',
  validated_held: 'Validated. An expected result is held for a person.',
  validated_clear: 'Validated with no blocking findings. Not yet submitted for review.',
  review_awaiting_review: 'Submitted. Awaiting an independent reviewer.',
  review_returned: 'Returned to the author for changes.',
  review_rejected: 'Rejected by an independent reviewer.',
  review_approved: 'Approved, but not on the selected baseline.',
}
const stateTag: Record<TraceState, string> = {
  approved: 'outcome-clear', blocked: 'outcome-blocked', stale: 'outcome-held', pending: 'state-open',
}

/** FR-M06.01 and FR-M06.06: read-only links from baseline clauses to cases, validation and approval. */
export function TraceMatrix({ project }: { project: Project }) {
  const [params] = useSearchParams()
  const [baseline, setBaseline] = useState(params.get('baselineId') ?? '')
  const [state, setState] = useState('')
  const query = new URLSearchParams()
  if (baseline) query.set('baselineId', baseline)
  if (state) query.set('state', state)
  const { resource, fallback } = useResource<Trace>(base(project) + '/trace' + (query.size ? '?' + query : ''))
  const data = resource?.value
  return <div className="stack">
    <PageTitle title="Traceability" intro="Links each approved clause to the test cases that cite it. Read-only.
      Approval counts only on the current baseline."/>
    <div className="trace-filters">
      {data && data.baselines.length > 0 && <div className="field">
        <label htmlFor="trace-baseline">Baseline</label>
        <select id="trace-baseline" value={baseline} onChange={e => setBaseline(e.target.value)}>
          <option value="">Current</option>
          {data.baselines.filter(item => !item.current).map(item =>
            <option key={item.id} value={item.id}>Baseline {item.sequence} (superseded)</option>)}
        </select></div>}
      <div className="field">
        <label htmlFor="trace-state">Show</label>
        <select id="trace-state" value={state} onChange={e => setState(e.target.value)}>
          <option value="">All requirements</option>
          <option value="uncovered">With uncovered clauses</option>
          {(Object.keys(stateLabel) as TraceState[]).map(item => <option key={item} value={item}>With {stateLabel[item].toLowerCase()} cases</option>)}
        </select></div>
    </div>
    {!data ? fallback : !data.baseline ? <Notice>No requirement has been approved yet, so there is nothing to trace.</Notice>
      : <TraceBody project={project} data={data}/>}
  </div>
}

function TraceBody({ project, data }: { project: Project; data: Trace }) {
  const t = data.totals
  return <>
    {data.baseline && data.baseline.sequence > 1 && <p><Link to={base(project) + '/baselines/' + data.baseline.id + '/impact'}>
      What changed when baseline {data.baseline.sequence} replaced the previous one</Link></p>}
    {!data.baseline?.current && <Notice>Baseline {data.baseline?.sequence} is superseded. It is shown as history and
      no case counts as approved on it.</Notice>}
    <dl className="trace-totals" aria-label="Trace totals">
      {([['Requirements', t.requirements], ['Clauses', t.clauses], ['Uncovered clauses', t.uncovered], ['Cases', t.cases],
        ['Approved', t.approved], ['Pending', t.pending], ['Blocked', t.blocked], ['Stale', t.stale],
        ['Unresolved links', t.unresolved]] as const).map(([name, value]) =>
        <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
    </dl>
    {data.requirements.length === 0 && <p>No requirement matches this filter.</p>}
    {data.requirements.map(entry => <section className="panel stack" key={entry.requirementId}
      aria-labelledby={'trace-' + entry.requirementId}>
      <h2 id={'trace-' + entry.requirementId}>
        <Link to={base(project) + '/requirements/' + entry.requirementId}>{entry.code} · {entry.title}</Link>
        <small> revision {entry.revision}</small></h2>
      <h3>Clauses</h3>
      <ol className="questions">{entry.clauses.map(clause => <li key={clause.id} className="question">
        <div className="question-head"><strong>Clause {clause.ordinal}</strong>
          <span className="tags"><span className={'tag ' + (clause.covered ? 'state-answered' : 'state-open')}>
            {clause.covered ? 'Covered' : 'Uncovered'}</span>
          {clause.rule && <span className="tag">{clause.rule === 'confirmed' ? 'Confirmed rule' : 'Informal'}</span>}</span></div>
        <p>{clause.text}</p>
        {clause.cases.length > 0 && <ul className="trace-links" aria-label={'Cases citing clause ' + clause.ordinal}>
          {clause.cases.map(link => <li key={link.caseId}><Link to={base(project) + '/cases/' + link.caseId}>{link.caseCode}</Link>
            {' '}step {link.steps.join(', ')} · {stateLabel[link.state].toLowerCase()}</li>)}</ul>}
      </li>)}</ol>
      <h3>Cases</h3>
      {entry.cases.length === 0 ? <p>No active case cites this requirement.</p>
        : <ul className="trace-cases">{entry.cases.map(item => <li key={item.id}>
          <div><Link to={base(project) + '/cases/' + item.id}>{item.code} · {item.title}</Link>
            <small> {label(item.category)} · revision {item.revision} · source revision {item.sourceRevision}</small>
            <p className="help-text">{reasonLabel[item.reason] ?? label(item.reason)}</p>
            {item.automation?.map(line => <p key={line} className="help-text" style={{overflowWrap:'anywhere'}}>
              <Link to={base(project) + '/execution'}>Execution</Link> · {line}</p>)}
            {item.run && <p className="help-text">Manual run <Link to={base(project) + '/runs/' + item.run.id}>{item.run.code}</Link>
              {' · '}{item.run.outcome ? label(item.run.outcome).toLowerCase() : 'not finished'}
              {item.run.defects.map(defect => <span key={defect.id}>{' · '}<Link to={base(project) + '/defects/' + defect.id}>{defect.code}</Link>
                {' '}{label(defect.state).toLowerCase()}</span>)}</p>}</div>
          <span className={'tag ' + stateTag[item.state]}>{stateLabel[item.state]}</span>
        </li>)}</ul>}
      {entry.unresolved.length > 0 && <Notice>{entry.unresolved.length} citation(s) point to clauses that are not in this
        revision: {entry.unresolved.map(item => item.caseCode + ' step ' + item.step).join(', ')}. They need reconciliation.</Notice>}
    </section>)}
    <div className="actions">
      <button className="secondary" disabled aria-describedby="trace-export-help"><Download/>Export</button>
    </div>
    <small className="help-text" id="trace-export-help">Export is disabled until the data owner approves how trace
      data may be distributed.</small>
  </>
}
