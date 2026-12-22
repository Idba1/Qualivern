import { useState } from 'react'
import { Link } from 'react-router'
import type { Project, Readiness as ReadinessData, ReadinessGate } from './api'
import { label, Notice, PageTitle, useResource } from './ui'

// M10 read-only readiness. Without an approved release policy (D5) nothing passes, scores or decides.
const base = (project: Project) => '/projects/' + project.id
const stateLabel: Record<ReadinessGate['state'], string> = { available: 'Evidence available', stale: 'Stale', unavailable: 'Unavailable' }
const stateTag: Record<ReadinessGate['state'], string> = { available: 'state-open', stale: 'outcome-held', unavailable: 'outcome-held' }
const reasonLabel: Record<ReadinessGate['reason'], string> = {
  derived: 'Derived from current records.', baseline_superseded: 'From a replaced baseline.',
  baseline_required: 'No baseline has been approved.', no_completed_run: 'No finished run on this baseline.',
  no_scope: 'No regression scope on this baseline.', no_observed_run: 'The scope has not been run.',
  lab_unavailable: 'No dedicated Android lab is configured.',
  decision_pending: 'Waits for an owner decision.',
}
const blockerLabel: Record<string, string> = {
  uncovered_clauses: 'Clauses without a case', cases_not_approved: 'Cases not approved', unreconciled_impact: 'Impact checks to reconcile',
  failed_runs: 'Failed manual runs', failed_attempts: 'Failed automated attempts', prior_confirmed_defects: 'Confirmed defects from earlier baselines', confirmed_defects: 'Confirmed defects', regressions: 'Regressions',
}
const routes: Record<string, string> = { execution: '/execution', trace: '/trace', runs: '/runs', defects: '/defects', regression: '/regression', impact: '/trace' }

export function Readiness({ project }: { project: Project }) {
  const [baselineId, setBaselineId] = useState('')
  const { resource, fallback } = useResource<ReadinessData>(base(project) + '/readiness' + (baselineId ? '?baselineId=' + baselineId : ''))
  if (!resource) return fallback
  const data = resource.value
  const destination = (link: string) => {
    if (link === 'impact' && data.baseline) return base(project) + '/baselines/' + data.baseline.id + '/impact'
    const filter = link === 'trace' && data.baseline && !data.baseline.current ? '?baselineId=' + data.baseline.id : ''
    return base(project) + (routes[link] ?? '') + filter
  }
  return <>
    <PageTitle title="Release readiness" intro="Facts from the current records. No gate passes and no decision is made until a release policy is approved."/>
    <Notice>Release policy not approved. Score and decision are withheld.</Notice>
    {data.baselines.length > 1 && <select aria-label="Baseline" value={baselineId || data.baseline?.id || ''} onChange={e => setBaselineId(e.target.value)}>
      {data.baselines.map(item => <option key={item.id} value={item.id}>Baseline {item.sequence}{item.current ? ' (current)' : ''}</option>)}
    </select>}
    {data.blockers.length > 0 && <section className="panel stack" aria-labelledby="blockers-heading">
      <h2 id="blockers-heading">Blockers</h2>
      <ul>{data.blockers.map(item => <li key={item.kind}>
        <Link to={destination(item.link)}>{blockerLabel[item.kind] ?? label(item.kind)}</Link>: {item.count}</li>)}</ul>
    </section>}
    <ul className="trace-cases" aria-label="Gates">{data.gates.map(gate => <li key={gate.key}>
      <div><strong>{gate.link ? <Link to={destination(gate.link)}>{gate.label}</Link> : gate.label}</strong>
        <p className="help-text">{reasonLabel[gate.reason]}{gate.decisions.length > 0 && ' ' + gate.decisions.join(', ') + '.'}
          {Object.entries(gate.figures).map(([key, value]) => ` · ${label(key)} ${value}`).join('')}
          {gate.sourceTime && ` · ${gate.key === 'traceability' ? 'Baseline created' : 'Source time'} ${new Date(gate.sourceTime).toLocaleString()}`}</p></div>
      <span className={'tag ' + stateTag[gate.state]}>{stateLabel[gate.state]}</span>
    </li>)}</ul>
  </>
}
