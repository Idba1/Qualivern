import { useState } from 'react'
import { Link } from 'react-router'
import { ArrowLeft, ChevronRight, ShieldCheck } from 'lucide-react'
import type { CaseDisposition, CaseReview, CaseReviewDetail, CaseRevision, Project, Resource } from './api'
import { ValidationResult } from './Cases'
import { label, Notice, PageTitle, useAccount, useList, useResource, useWrite } from './ui'

const base = (project: Project) => '/projects/' + project.id
const reviewer = (project: Project) => project.roles.includes('independent_reviewer') && !project.roles.includes('author')

export function ReviewQueue({ project }: { project: Project }) {
  const [outcome, setOutcome] = useState('')
  if (!reviewer(project)) return <Notice>Only independent reviewers can open this queue.</Notice>
  return <div className="stack">
    <PageTitle title="Case reviews" intro="Pending submissions you can review. Cases you contributed to are excluded."/>
    <div className="tools wrap">
      <label htmlFor="queue-outcome">Validation</label>
      <select id="queue-outcome" value={outcome} onChange={e => setOutcome(e.target.value)}>
        <option value="">All pending</option>
        <option value="clear">Ready for review</option>
        <option value="held">Assessment only</option>
      </select>
    </div>
    <QueueRows key={outcome} path={base(project) + '/reviews'} outcome={outcome}/>
  </div>
}

function QueueRows({ path, outcome }: { path: string; outcome: string }) {
  const { items, total, fallback, controls } = useList<CaseReview>(path + (outcome ? '?outcome=' + outcome : ''))
  if (!items) return fallback
  return <>
    <h2 aria-live="polite">{total} pending {total === 1 ? 'review' : 'reviews'}</h2>
    {!items.length && <p className="panel">No pending cases match this view.</p>}
    <ul className="record-list">{items.map(item => <li key={item.id}>
      <Link className="panel record" to={path + '/' + item.id}>
        <span className="record-code">{item.caseCode}<small>Revision {item.caseRevision}</small></span>
        <span className="record-title">{item.title}<small>{item.submittedByName} · {new Date(item.submittedAt).toLocaleString()}</small></span>
        <span className="tags"><span className={'tag outcome-' + item.validationOutcome}>
          {item.validationOutcome === 'held' ? 'Assessment only' : 'Ready for review'}</span></span>
        <ChevronRight className="open"/>
      </Link>
    </li>)}</ul>
    {controls}
  </>
}

function Revision({ value, previous }: { value: CaseRevision; previous?: CaseRevision | null }) {
  return <div className="stack">
    <h3>{previous === undefined ? 'Previous' : 'Submitted'} · revision {value.revision}</h3>
    <strong>{value.title}</strong>
    <small>{label(value.origin)} · {label(value.category)} · Source revision {value.sourceRevision}</small>
    <p>Preconditions · {value.preconditions ?? 'None'}<br/>Priority · {value.priority ?? 'Not set'}</p>
    <ol className="questions">{value.steps.map((step, index) => {
      const before = previous?.steps[index]
      return <li key={step.ordinal} className="question">
        <strong>{step.ordinal}. {step.action}</strong>
        {previous && JSON.stringify(before) !== JSON.stringify(step) && <span className="tag state-open fit">
          {before ? 'Changed' : 'Added'}</span>}
        {step.testData.map((item, i) => <p key={i}>{item.name} · {item.value}</p>)}
        <p>Expected · {step.assertion.expected}</p>
        {typeof step.assertion.predicate?.expects === 'string' && <small>Claim · {label(step.assertion.predicate.expects)}</small>}
        {step.assertion.sources.map(source => <p className="answer" key={source.clauseId}>
          “{source.text}” <small>{label(source.kind)} · span {source.start}–{source.end}</small></p>)}
      </li>
    })}</ol>
  </div>
}

export function ReviewDetail({ project, reviewId }: { project: Project; reviewId: string }) {
  const path = base(project) + '/reviews/' + encodeURIComponent(reviewId)
  const { resource, fallback, refresh } = useResource<CaseReviewDetail>(path)
  const [saved, setSaved] = useState<Resource<CaseReviewDetail>>()
  const current = saved ?? resource
  if (!current) return fallback
  const { review, proposed, previous, validation, generationMethod, assessments, evidenceComplete, canReview } = current.value
  if (review.id !== reviewId || review.caseVersionId !== proposed.id || review.contentHash !== proposed.contentHash ||
      review.validationId !== validation.id || review.caseId !== validation.caseId || validation.caseVersionId !== proposed.id ||
      review.baselineId !== validation.baselineId || review.validationOutcome !== validation.outcome)
    return <Notice>This review could not be verified.</Notice>
  return <div className="stack">
    <div className="actions">
      {reviewer(project) && <Link className="back" to={base(project) + '/reviews'}><ArrowLeft/>Case reviews</Link>}
      <Link className="back" to={base(project) + '/cases/' + review.caseId}>Open test case<ChevronRight/></Link>
    </div>
    <PageTitle title={review.caseCode + ' · ' + label(review.state)}
      intro={'Submitted by ' + review.submittedByName + ' · ' + new Date(review.submittedAt).toLocaleString()}/>
    {!review.current && <Notice>This review is historical. The case or its baseline has changed.</Notice>}
    {!evidenceComplete && <Notice>The snapshot is missing evidence. Approval is unavailable.</Notice>}
    {review.decision && <section className="panel stack" role="status">
      <h2>{label(review.decision.outcome)} by {review.decision.reviewerName}</h2>
      <p>{review.decision.reason}</p><small>{new Date(review.decision.decidedAt).toLocaleString()}</small>
    </section>}
    <section className="panel stack">
      <h2>Review snapshot</h2>
      <dl className="meta">
        <div><dt>Generation</dt><dd>{generationMethod}</dd></div>
        <div><dt>Baseline</dt><dd><code title={review.baselineId}>{review.baselineId.slice(0, 12)}</code></dd></div>
        <div><dt>Snapshot hash</dt><dd><code title={review.snapshotHash}>{review.snapshotHash.slice(0, 16)}</code></dd></div>
      </dl>
      {!previous && <p>This is the first revision.</p>}
      <div className={previous ? 'field-row' : ''}>
        {previous && <Revision value={previous}/>}
        <Revision value={proposed} previous={previous}/>
      </div>
    </section>
    <section className="panel stack">
      <h2><ShieldCheck className="inline"/>Validation evidence</h2>
      <ValidationResult validation={validation}/>
    </section>
    {assessments.map(item => <section key={item.findingOrdinal} className="panel stack">
      <h2>Human assessment · finding {item.findingOrdinal}</h2>
      <small>{item.reviewerName} · {new Date(item.createdAt).toLocaleString()}</small>
      <p>Interpretation · {item.interpretation}</p><p>Evidence · {item.evidence}</p><p>Reason · {item.reason}</p>
    </section>)}
    {canReview && review.current && review.state === 'awaiting_review' && reviewer(project) &&
      <ReviewActions key={current.tag} path={path} current={current}
      onSaved={setSaved} reload={() => { setSaved(undefined); refresh() }}/>}
  </div>
}

function ReviewActions({ path, current, onSaved, reload }: {
  path: string; current: Resource<CaseReviewDetail>; onSaved: (value: Resource<CaseReviewDetail>) => void; reload: () => void
}) {
  const { offline } = useAccount()
  const { review, validation, assessments, evidenceComplete, canApprove } = current.value
  const eligible = canApprove && evidenceComplete && validation.current && validation.outcome === 'clear'
  const remaining = validation.findings.filter(f => f.class === 'held' && !assessments.some(a => a.findingOrdinal === f.ordinal))
  const [ordinal, setOrdinal] = useState(remaining[0]?.ordinal)
  const [note, setNote] = useState({ interpretation: '', evidence: '', reason: '' })
  const [reason, setReason] = useState('')
  const [confirm, setConfirm] = useState<CaseDisposition>()
  const assessment = useWrite<CaseReviewDetail>(path + '/assessments', 'POST')
  const decision = useWrite<CaseReviewDetail>(path + '/decisions', 'POST')
  const error = decision.error ?? assessment.error
  const stale = error?.status === 412 || error?.status === 409
  const busy = assessment.busy || decision.busy || offline || !current.tag || stale
  async function assess() {
    const saved = await assessment.send({ findingOrdinal: ordinal, ...note }, current.tag ?? undefined)
    if (saved) onSaved(saved)
  }
  async function decide() {
    if (!confirm) return
    const saved = await decision.send({ outcome: confirm, reason: reason.trim(),
      confirmedReason: confirm === 'approved' ? reason.trim() : null }, current.tag ?? undefined)
    if (saved) onSaved(saved)
  }
  const actions: Record<CaseDisposition, string> = { approved: 'Approve', returned: 'Request changes', rejected: 'Reject' }
  return <section className="panel stack">
    {review.validationOutcome === 'held' && <p className="help">Assessment only. Record your interpretation separately, then
      request changes or reject the case. A human note cannot clear a hold.</p>}
    {evidenceComplete && remaining.length > 0 && <>
      <h2>Assess a held finding</h2>
      <div className="field"><label htmlFor="held-finding">Finding</label>
        <select id="held-finding" value={ordinal} disabled={busy} onChange={e => {
          setOrdinal(Number(e.target.value)); setNote({ interpretation: '', evidence: '', reason: '' })
        }}>
          {remaining.map(f => <option key={f.ordinal} value={f.ordinal}>Step {f.step} · {label(f.reasonCode)}</option>)}
        </select>
      </div>
      {(['interpretation', 'evidence', 'reason'] as const).map(key => <div className="field" key={key}>
        <label htmlFor={'assessment-' + key}>{key === 'reason' ? 'Assessment reason' : label(key)}</label>
        <textarea id={'assessment-' + key} maxLength={2000} value={note[key]} disabled={busy}
          onChange={e => setNote({ ...note, [key]: e.target.value })}/>
      </div>)}
      <button className="secondary fit" disabled={busy || !Object.values(note).every(s => s.trim())} onClick={assess}>
        Record assessment</button>
    </>}
    <h2>Review decision</h2>
    <div className="field"><label htmlFor="review-reason">Decision reason</label>
      <textarea id="review-reason" maxLength={2000} value={reason} disabled={busy}
        onChange={e => { setReason(e.target.value); setConfirm(undefined); decision.clear() }}/></div>
    {error && <Notice>{stale ? 'The review changed. Reload the snapshot before continuing.' : error.message}</Notice>}
    {stale && <button className="secondary fit" onClick={reload}>Reload snapshot</button>}
    {confirm ? <div className="stack" aria-live="polite">
      <p>{actions[confirm]} · {review.caseCode} revision {review.caseRevision}</p>
      <p className="help">{reason.trim()}</p>
      <div className="actions">
        <button className="secondary" disabled={decision.busy} onClick={() => setConfirm(undefined)}>Cancel</button>
        <button className="primary" disabled={busy} onClick={decide}>
          {confirm === 'approved' ? 'Confirm approval' : confirm === 'returned' ? 'Confirm return' : 'Confirm rejection'}
        </button>
      </div>
    </div> : <div className="actions">
      {(['returned', 'rejected', 'approved'] as const).map(choice => <button key={choice}
        className={choice === 'approved' ? 'primary' : choice === 'rejected' ? 'secondary danger' : 'secondary'}
        disabled={busy || !reason.trim() || (choice === 'approved' && !eligible)} onClick={() => setConfirm(choice)}>
        {actions[choice]}</button>)}
    </div>}
  </section>
}
