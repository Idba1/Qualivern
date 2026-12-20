import { useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  ArrowLeft, BadgeCheck, CheckCircle2, ChevronRight, CircleDashed, FileText, Gavel, History, ListChecks, LockKeyhole,
  MessageCircleQuestion, Pencil, Plus, RotateCw, ScanSearch, Search, Send, Undo2, X, XCircle,
} from 'lucide-react'
import {
  comparators, priorities, requirementKinds, type FrozenClause, type Project, type Question, type Requirement,
  type RequirementInput, type RequirementSummary, type Resource, type Revision, ruleText,
} from './api'
import { GeneratePanel } from './Cases'
import { InputError, label, Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'

const isAuthor = (project: Project) => project.roles.includes('author')
const stateLabel = { draft: 'Draft', awaiting_review: 'Awaiting review', approved: 'Approved',
  returned: 'Returned to author', rejected: 'Rejected' } as const
const revisionTag = { draft: 'draft', submitted: 'awaiting_review', approved: 'approved', returned: 'returned',
  rejected: 'rejected' } as const
const stateIcon = { draft: CircleDashed, awaiting_review: Send, approved: BadgeCheck, returned: Undo2, rejected: XCircle }
const base = (project: Project) => '/projects/' + project.id

export function RequirementList({ project }: { project: Project }) {
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [kind, setKind] = useState('')
  const [priority, setPriority] = useState('')
  const [state, setState] = useState('')
  const params = new URLSearchParams({ sort: '-created_at' })
  for (const [key, value] of [['q', search], ['kind', kind], ['priority', priority], ['state', state]] as const) {
    if (value) params.set(key, value)
  }
  const path = base(project) + '/requirements?' + params.toString()
  const filtered = !!(search || kind || priority || state)
  function clear() { setQuery(''); setSearch(''); setKind(''); setPriority(''); setState('') }
  return <>
    <PageTitle title="Requirements" intro="Author, analyze and submit requirement revisions for independent review.">
      {isAuthor(project) && <Link to={base(project) + '/requirements/new'} className="primary"><Plus/>New requirement</Link>}
    </PageTitle>
    <div className="tools wrap">
      <form role="search" onSubmit={e => { e.preventDefault(); setSearch(query.trim()) }}>
        <div className="adorned">
          <Search/><input aria-label="Search requirements" type="search" placeholder="Search ID or title"
            value={query} onChange={e => { setQuery(e.target.value); if (!e.target.value) setSearch('') }}/>
        </div>
        <button className="secondary">Search</button>
      </form>
      <select aria-label="Filter by type" value={kind} onChange={e => setKind(e.target.value)}>
        <option value="">All types</option>
        {requirementKinds.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select>
      <select aria-label="Filter by priority" value={priority} onChange={e => setPriority(e.target.value)}>
        <option value="">All priorities</option>
        {priorities.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select>
      <select aria-label="Filter by review state" value={state} onChange={e => setState(e.target.value)}>
        <option value="">All states</option>
        <option value="draft">Draft</option>
        <option value="submitted">Awaiting review</option>
        <option value="approved">Approved</option>
        <option value="returned">Returned to author</option>
        <option value="rejected">Rejected</option>
      </select>
    </div>
    {filtered && <button className="ghost fit" onClick={clear}><X/> Clear filters</button>}
    <RequirementRows project={project} path={path} filtered={filtered} key={path}/>
  </>
}

function RequirementRows({ project, path, filtered }: { project: Project; path: string; filtered: boolean }) {
  const { items, fallback, controls } = useList<RequirementSummary>(path)
  if (!items) return fallback
  if (!items.length) return <div className="panel empty">
    <FileText/>
    <h2>{filtered ? 'No matching requirements' : 'No requirements yet'}</h2>
    <p>{filtered ? 'Change or clear the filters.' : isAuthor(project)
      ? 'Create the first requirement for this project.' : 'Requirements appear here when an author adds them.'}</p>
  </div>
  return <>
    <ul className="record-list" aria-label="Requirements">
      {items.map(item => <li key={item.id}>
        <Link className="panel record" to={base(project) + '/requirements/' + item.id}>
          <span className="record-code">{item.code}<small>Revision {item.revision}</small></span>
          <span className="record-title">{item.title}</span>
          <span className="tags">
            <span className="tag">{label(item.kind)}</span>
            <span className={'tag priority-' + item.priority}>{label(item.priority)}</span>
            <span className={'tag state-' + item.reviewState}>{stateLabel[item.reviewState]}</span>
          </span>
          <ChevronRight className="open"/>
        </Link>
      </li>)}
    </ul>
    {controls}
  </>
}

const empty: RequirementInput = { title: '', kind: 'requirement', priority: 'medium', body: '', sourceRef: null, criteria: [] }
const fromRevision = (value: RequirementInput): RequirementInput => ({
  title: value.title, kind: value.kind, priority: value.priority, body: value.body,
  sourceRef: value.sourceRef, criteria: value.criteria,
})

export function RequirementEditor({ project, existing, onSaved, onCancel }: {
  project: Project; existing?: Resource<Requirement>; onSaved?: (saved: Resource<Requirement>) => void; onCancel?: () => void
}) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const initial = existing ? fromRevision(existing.value.head) : empty
  const [form, setForm] = useState(initial)
  const [criteria, setCriteria] = useState(initial.criteria.join('\n'))
  const [missing, setMissing] = useState<string[]>([])
  const path = existing ? base(project) + '/requirements/' + existing.value.id + '/versions' : base(project) + '/requirements'
  const save = useWrite<Requirement>(path, 'POST')
  const title = useRef<HTMLInputElement>(null)
  const payload: RequirementInput = {
    ...form, title: form.title.trim(), sourceRef: form.sourceRef?.trim() || null,
    criteria: criteria.split('\n').map(line => line.trim()).filter(Boolean),
  }
  const dirty = JSON.stringify(payload) !== JSON.stringify(initial)
  const release = useDraft(dirty)
  const update = (patch: Partial<RequirementInput>) => { setForm({ ...form, ...patch }); save.clear() }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const blank = [!payload.title && 'title', !payload.body.trim() && 'body'].filter(Boolean) as string[]
    setMissing(blank)
    if (blank.length) { title.current?.focus(); return }
    const result = await save.send(payload, existing?.tag ?? undefined)
    if (!result) return
    release()
    if (onSaved) onSaved(result)
    else void navigate(base(project) + '/requirements/' + result.value.id, { replace: true })
  }
  const code = save.error?.problem.code
  const fieldError = (name: string) => missing.includes(name) || !!save.error?.field(name)
  return <form className="panel stack" onSubmit={submit} noValidate>
    <fieldset disabled={save.busy} className="stack">
      <div className="field">
        <label htmlFor="req-title">Title</label>
        <input id="req-title" ref={title} value={form.title} maxLength={200} autoComplete="off"
          onChange={e => update({ title: e.target.value })}
          aria-invalid={fieldError('title')} aria-describedby={fieldError('title') ? 'req-title-error' : undefined}/>
        <InputError id="req-title-error">{fieldError('title') && 'Enter a title.'}</InputError>
      </div>
      <div className="field-row">
        <div className="field">
          <label htmlFor="req-kind">Type</label>
          <select id="req-kind" value={form.kind} onChange={e => update({ kind: e.target.value as RequirementInput['kind'] })}>
            {requirementKinds.map(item => <option key={item} value={item}>{label(item)}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="req-priority">Priority</label>
          <select id="req-priority" value={form.priority} onChange={e => update({ priority: e.target.value as RequirementInput['priority'] })}>
            {priorities.map(item => <option key={item} value={item}>{label(item)}</option>)}
          </select>
        </div>
      </div>
      <div className="field">
        <label htmlFor="req-body">Requirement text</label>
        <textarea id="req-body" rows={6} value={form.body} maxLength={20000} onChange={e => update({ body: e.target.value })}
          aria-invalid={fieldError('body')} aria-describedby={fieldError('body') ? 'req-body-error' : 'req-body-hint'}/>
        <span className="help" id="req-body-hint">Write each obligation as its own sentence. Analysis keeps your exact wording.</span>
        <InputError id="req-body-error">{fieldError('body') && 'Enter the requirement text.'}</InputError>
      </div>
      <div className="field">
        <label htmlFor="req-criteria">Acceptance criteria <span className="optional">(one per line, optional)</span></label>
        <textarea id="req-criteria" rows={4} value={criteria} onChange={e => { setCriteria(e.target.value); save.clear() }}/>
      </div>
      <div className="field">
        <label htmlFor="req-source">Source <span className="optional">(optional)</span></label>
        <input id="req-source" value={form.sourceRef ?? ''} maxLength={500} placeholder="Meeting notes, ticket or document"
          onChange={e => update({ sourceRef: e.target.value })}/>
      </div>
    </fieldset>
    {save.error && <Notice>{code === 'no_change' ? 'Nothing changed since the current revision.'
      : save.error.status === 412 ? 'Someone saved a newer revision. Reload the requirement and reapply your edits.'
      : save.error.message}</Notice>}
    <div className="form-actions">
      <button type="button" className="secondary" disabled={save.busy}
        onClick={() => { release(); if (onCancel) onCancel(); else void navigate(base(project) + '/requirements') }}>Cancel</button>
      <button className="primary" disabled={save.busy || offline || (!!existing && !dirty)}>
        {save.busy ? 'Saving…' : existing ? 'Save new revision' : 'Create requirement'}
      </button>
    </div>
  </form>
}

export function NewRequirement({ project }: { project: Project }) {
  if (!isAuthor(project)) return <Notice>Only project authors can create requirements.</Notice>
  return <div className="editor stack">
    <Link className="back" to={base(project) + '/requirements'}><ArrowLeft/>Back to requirements</Link>
    <PageTitle title="New requirement" intro="Saved text becomes draft revision 1. It is not approved."/>
    <RequirementEditor project={project}/>
  </div>
}

export function RequirementDetail({ project, requirementId }: { project: Project; requirementId: string }) {
  const path = base(project) + '/requirements/' + encodeURIComponent(requirementId)
  const { resource, fallback, refresh } = useResource<Requirement>(path)
  const [local, setLocal] = useState<Resource<Requirement>>()
  const current = local && resource && local.value.id === resource.value.id ? local : resource
  const [editing, setEditing] = useState(false)
  if (!current) return fallback
  const value = current.value
  if (value.projectId !== project.id) return <Notice>This requirement is unavailable.</Notice>
  const author = isAuthor(project)
  const reload = () => { setLocal(undefined); refresh() }
  const saved = (next: Resource<Requirement>) => { setLocal(next); setEditing(false) }
  return <div className="stack">
    <Link className="back" to={base(project) + '/requirements'}><ArrowLeft/>Back to requirements</Link>
    <PageTitle title={value.code + ' · ' + value.head.title}
      intro={'Revision ' + value.head.revision + ' · ' + label(value.head.kind) + ' · ' + label(value.head.priority) + ' priority'}>
      <div className="actions">
        <button className="secondary" onClick={reload}><RotateCw/>Refresh</button>
        {author && !editing && <button className="secondary" onClick={() => setEditing(true)}><Pencil/>Edit</button>}
      </div>
    </PageTitle>
    <ReviewStatus requirement={value}/>
    {editing
      ? <RequirementEditor project={project} existing={current} onSaved={saved} onCancel={() => setEditing(false)}/>
      : <RevisionText requirement={value}/>}
    {!editing && <AnalysisPanel project={project} requirement={current} onChange={setLocal} reload={reload}/>}
    {!editing && value.approvedRevision !== null && <GeneratePanel project={project} requirement={value}/>}
    {!editing && value.head.state === 'submitted' && value.viewer.reviewer &&
      <ReviewPanel project={project} requirement={current} onChange={setLocal}/>}
    <RevisionHistory project={project} requirement={value}/>
  </div>
}

function RevisionText({ requirement }: { requirement: Requirement }) {
  const head = requirement.head
  return <section className="panel stack" aria-labelledby="text-heading">
    <h2 id="text-heading"><FileText className="inline"/>Requirement text</h2>
    <p className="prose">{head.body}</p>
    {head.criteria.length > 0 && <><h3>Acceptance criteria</h3>
      <ol className="criteria">{head.criteria.map((item, index) => <li key={index}>{item}</li>)}</ol></>}
    <dl className="meta">
      <div><dt>Source</dt><dd>{head.sourceRef || 'Not recorded'}</dd></div>
      <div><dt>Content hash</dt><dd><code>{head.contentHash.slice(0, 16)}</code></dd></div>
    </dl>
  </section>
}

function AnalysisPanel({ project, requirement, onChange, reload }: {
  project: Project; requirement: Resource<Requirement>; onChange: (next: Resource<Requirement>) => void; reload: () => void
}) {
  const value = requirement.value
  const head = value.head
  const analysis = value.analysis
  const author = isAuthor(project)
  const analyze = useWrite<Requirement>(base(project) + '/requirement-versions/' + head.id + '/analyses', 'POST')
  const submit = useWrite<Requirement>(base(project) + '/requirement-versions/' + head.id + '/submissions', 'POST')
  const blocking = analysis?.questions.filter(item => item.required && item.status !== 'answered') ?? []
  // Submitted and decided revisions are frozen. Only a successor revision changes them.
  const submitted = head.state !== 'draft'
  async function run(write: typeof analyze, tag?: string) {
    const result = await write.send({}, tag)
    if (result) onChange(result)
  }
  const error = analyze.error ?? submit.error
  return <section className="panel stack" aria-labelledby="analysis-heading">
    <div className="section-head">
      <h2 id="analysis-heading"><ScanSearch className="inline"/>Analysis</h2>
      {author && !submitted && <button className="secondary" disabled={analyze.busy} onClick={() => run(analyze)}>
        <ScanSearch/>{analyze.busy ? 'Analyzing…' : analysis ? 'Analyze again' : 'Analyze'}</button>}
    </div>
    <p className="help">Rule-based analysis of the exact wording. No AI model is used and no limit is invented.
      A missing or vague limit becomes a question for the author.</p>
    {!analysis ? <p>This revision has not been analyzed.</p> : <>
      {analysis.insufficientSource && <Notice>The text is too short to analyze. Add the actor and the expected behavior.</Notice>}
      <dl className="meta grid">
        <div><dt>Actors</dt><dd>{analysis.actors.join(', ') || 'None found'}</dd></div>
        <div><dt>Conditions</dt><dd>{analysis.conditions.join('; ') || 'None found'}</dd></div>
        <div><dt>Inputs</dt><dd>{analysis.inputs.join(', ') || 'None found'}</dd></div>
        <div><dt>Expected behavior</dt><dd>{analysis.expectedBehavior.join('; ') || 'None found'}</dd></div>
      </dl>
      <h3><ListChecks className="inline"/>Clauses</h3>
      <ol className="clauses">
        {analysis.clauses.map(clause => <li key={clause.ordinal}>
          <span>{clause.text}</span>
          <span className={'tag ' + (clause.mode === 'formal_candidate' ? 'state-formal' : '')}>
            {clause.mode === 'formal_candidate' && clause.proposal
              ? `Proposed rule: ${clause.proposal.comparator} ${clause.proposal.bound} ${clause.proposal.unit}`
              : 'Informal, needs human evaluation'}</span>
        </li>)}
      </ol>
      <h3><MessageCircleQuestion className="inline"/>Questions</h3>
      {analysis.questions.length === 0 ? <p>No open questions.</p> :
        <ul className="questions">{analysis.questions.map(question =>
          <QuestionItem key={question.id} project={project} question={question} requirement={requirement}
            disabled={!author || submitted} onChange={onChange} reload={reload}/>)}</ul>}
    </>}
    {error && <Notice>{error.problem.code === 'clarification_required'
      ? 'Answer every required question before submitting. Deferred questions still block submission.'
      : error.problem.code === 'analysis_required' ? 'Analyze this revision before submitting it.'
      : error.status === 412 ? 'This requirement changed. Refresh before submitting.' : error.message}</Notice>}
    {head.state === 'submitted' ? <Notice ok>Revision {head.revision} was submitted. Its clauses and spans are frozen.</Notice>
      : submitted ? null
      : author && <div className="form-actions">
        <button className="primary" disabled={submit.busy || !analysis || blocking.length > 0}
          onClick={() => run(submit, requirement.tag ?? undefined)}>
          <Send/>{submit.busy ? 'Submitting…' : 'Submit for review'}</button>
      </div>}
    {head.state === 'submitted' && head.frozenClauses.length > 0 && <p className="help">
      {head.frozenClauses.length} frozen clauses ({head.frozenClauses.filter(c => c.mode === 'formal_candidate').length} with
      proposed rules). Rule confirmation belongs to an independent reviewer.</p>}
  </section>
}

function QuestionItem({ project, question, requirement, disabled, onChange, reload }: {
  project: Project; question: Question; requirement: Resource<Requirement>; disabled: boolean
  onChange: (next: Resource<Requirement>) => void; reload: () => void
}) {
  const [answer, setAnswer] = useState('')
  const [source, setSource] = useState('')
  const [blank, setBlank] = useState(false)
  const write = useWrite<Requirement>(base(project) + '/requirement-questions/' + question.id + '/clarifications', 'POST')
  const id = 'answer-' + question.id
  async function send(action: 'answer' | 'defer') {
    if (action === 'answer' && !answer.trim()) { setBlank(true); return }
    const result = await write.send(action === 'answer'
      ? { action, response: answer.trim(), sourceRef: source.trim() || null } : { action },
      action === 'answer' ? requirement.tag ?? undefined : undefined)
    if (result) onChange(result)
  }
  return <li className="question">
    <div className="question-head">
      <strong>{question.prompt}</strong>
      <span className={'tag state-' + question.status}>{label(question.status)}{question.required ? ' · required' : ''}</span>
    </div>
    {question.status === 'answered' ? <p className="answer"><CheckCircle2 className="inline"/>{question.response}
      {question.sourceRef && <small> Source: {question.sourceRef}</small>}</p>
      : !disabled && <div className="stack">
        <div className="field">
          <label htmlFor={id}>Clarification</label>
          <textarea id={id} rows={2} value={answer} onChange={e => { setAnswer(e.target.value); setBlank(false); write.clear() }}
            aria-invalid={blank} aria-describedby={blank ? id + '-error' : undefined}/>
          <InputError id={id + '-error'}>{blank && 'Enter a clarification before answering.'}</InputError>
        </div>
        <div className="field">
          <label htmlFor={id + '-source'}>Source <span className="optional">(optional)</span></label>
          <input id={id + '-source'} value={source} onChange={e => setSource(e.target.value)}/>
        </div>
        {write.error && <Notice>{write.error.problem.code === 'analysis_not_current'
          ? 'The text changed after this analysis. Analyze again to answer.' : write.error.status === 412
          ? 'This requirement changed. Refresh and answer again.' : write.error.message}</Notice>}
        {write.error && <button className="ghost fit" onClick={reload}><RotateCw/>Refresh</button>}
        <div className="actions">
          {question.status === 'open' && <button className="secondary" disabled={write.busy} onClick={() => send('defer')}>Defer</button>}
          <button className="primary" disabled={write.busy} onClick={() => send('answer')}>Answer</button>
        </div>
      </div>}
  </li>
}

function RevisionHistory({ project, requirement }: { project: Project; requirement: Requirement }) {
  const [open, setOpen] = useState<number>()
  return <section className="panel stack" aria-labelledby="history-heading">
    <h2 id="history-heading"><History className="inline"/>Revision history</h2>
    <ol className="history">{requirement.revisions.map(item => <li key={item.id}>
      <button className="ghost" aria-expanded={open === item.revision}
        onClick={() => setOpen(open === item.revision ? undefined : item.revision)}>
        Revision {item.revision} · {item.title}
        <span className={'tag state-' + revisionTag[item.state]}>{stateLabel[revisionTag[item.state]]}</span>
        <small>{new Date(item.createdAt).toLocaleString()}</small>
      </button>
      {open === item.revision && <OldRevision project={project} requirement={requirement} revision={item.revision}/>}
    </li>)}</ol>
  </section>
}

function OldRevision({ project, requirement, revision }: { project: Project; requirement: Requirement; revision: number }) {
  const { resource, fallback } = useResource<Requirement['head']>(
    base(project) + '/requirements/' + requirement.id + '/versions/' + revision)
  if (!resource) return fallback
  return <div className="old-revision"><p className="prose">{resource.value.body}</p>
    {resource.value.criteria.length > 0 && <ol className="criteria">{resource.value.criteria.map((c, i) => <li key={i}>{c}</li>)}</ol>}
  </div>
}

function ReviewStatus({ requirement }: { requirement: Requirement }) {
  const { reviewState, approvedRevision, head } = requirement
  const Icon = stateIcon[reviewState]
  const decision = head.decision
  // Confirmed rules of a decided revision. Only these enter deterministic checks.
  const rules = head.state === 'submitted' ? [] : head.frozenClauses.flatMap(c =>
    c.ruleDecision?.decision === 'confirmed' ? [c.ruleDecision] : [])
  return <section className="panel info stack" aria-label="Review status">
    <p className="status"><Icon/>{stateLabel[reviewState]}</p>
    {approvedRevision === null
      ? <p><LockKeyhole className="inline"/> No approved revision. An independent reviewer who did not write this
        requirement must approve a submitted revision. Test generation stays unavailable until then.</p>
      : <p><BadgeCheck className="inline"/> Revision {approvedRevision} is approved and pinned in the current baseline.
        {approvedRevision !== head.revision && ' Later revisions do not replace it until they are approved.'}</p>}
    {decision && <div>
      <p><Gavel className="inline"/> {stateLabel[decision.outcome]} by {decision.reviewerName}: {decision.reason}</p>
      <p className="answer"><small>{new Date(decision.decidedAt).toLocaleString()}
        {decision.replacedRevision !== null && ` · Replaced revision ${decision.replacedRevision}. Impact review follows in M06.`}</small></p>
    </div>}
    {rules.length > 0 && <div>
      <h3><ListChecks className="inline"/>Confirmed rules</h3>
      <ul className="criteria">{rules.map(item => <li key={item.id}>
        {ruleText(item)}</li>)}</ul>
    </div>}
  </section>
}

function clauseText(head: Revision, clause: FrozenClause) {
  const source = clause.source === 'body' ? head.body : head.criteria[Number(clause.source.split(':')[1]) - 1] ?? ''
  return source.slice(clause.start, clause.end)
}

function ReviewPanel({ project, requirement, onChange }: {
  project: Project; requirement: Resource<Requirement>; onChange: (next: Resource<Requirement>) => void
}) {
  const value = requirement.value
  const head = value.head
  const decide = useWrite<Requirement>(base(project) + '/requirement-versions/' + head.id + '/decisions', 'POST')
  const [reason, setReason] = useState('')
  const undecided = head.frozenClauses.filter(c => c.mode === 'formal_candidate' && !c.ruleDecision)
  if (!value.viewer.independent) return <section className="panel stack" aria-labelledby="review-heading">
    <h2 id="review-heading"><Gavel className="inline"/>Independent review</h2>
    <Notice>You created, edited, clarified or submitted this requirement, so you cannot review it.</Notice>
  </section>
  async function send(outcome: 'approve' | 'return' | 'reject') {
    if (!reason.trim()) return
    const result = await decide.send({ outcome, reason: reason.trim() }, requirement.tag ?? undefined)
    if (result) { onChange(result); setReason('') }
  }
  const error = decide.error
  return <section className="panel stack" aria-labelledby="review-heading">
    <h2 id="review-heading"><Gavel className="inline"/>Independent review</h2>
    <p className="help">Confirm a rule only when the clause or a recorded answer states the limit and unit. Classify
      everything else as informal. Only confirmed rules enter deterministic checks.</p>
    <ol className="questions">{head.frozenClauses.map(clause =>
      <RuleItem key={clause.id} project={project} head={head} clause={clause} onChange={onChange}/>)}</ol>
    <div className="field">
      <label htmlFor="decision-reason">Decision reason</label>
      <textarea id="decision-reason" rows={3} value={reason} maxLength={2000}
        onChange={e => { setReason(e.target.value); decide.clear() }}/>
    </div>
    {undecided.length > 0 && <p className="help">Decide {undecided.length} proposed rule{undecided.length > 1 ? 's' : ''} before approving.</p>}
    {error && <Notice>{error.problem.code === 'rule_decisions_required' ? 'Decide every proposed rule before approving.'
      : error.problem.code === 'self_review' ? 'You cannot review a requirement you worked on.'
      : error.status === 412 || error.problem.code === 'revision_not_current'
        ? 'The author changed this requirement. Refresh before deciding.' : error.message}</Notice>}
    <div className="form-actions">
      <div className="actions">
        <button className="secondary" disabled={decide.busy || !reason.trim()} onClick={() => send('return')}><Undo2/>Return to author</button>
        <button className="ghost danger" disabled={decide.busy || !reason.trim()} onClick={() => send('reject')}><XCircle/>Reject</button>
      </div>
      <button className="primary" disabled={decide.busy || !reason.trim() || undecided.length > 0}
        onClick={() => send('approve')}><BadgeCheck/>{decide.busy ? 'Recording…' : 'Approve revision ' + head.revision}</button>
    </div>
  </section>
}

function RuleItem({ project, head, clause, onChange }: {
  project: Project; head: Revision; clause: FrozenClause; onChange: (next: Resource<Requirement>) => void
}) {
  const save = useWrite<Requirement>(base(project) + '/requirement-clauses/' + clause.id + '/rule-decisions', 'POST')
  const [form, setForm] = useState({
    condition: '', comparator: clause.proposal?.comparator ?? '<=', threshold: clause.proposal?.bound ?? '',
    unit: clause.proposal?.unit ?? '', consequence: '', otherwise: '',
  })
  const text = clauseText(head, clause)
  const decided = clause.ruleDecision
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => { setForm({ ...form, [key]: e.target.value }); save.clear() }
  async function send(decision: 'confirmed' | 'informal') {
    const body = decision === 'confirmed' ? { decision, ...form, otherwise: form.otherwise.trim() || null } : { decision }
    const result = await save.send(body)
    if (result) onChange(result)
  }
  const id = 'rule-' + clause.ordinal
  const pointers = new Set(save.error?.problem.errors?.map(item => item.pointer))
  return <li className="question">
    <div className="question-head">
      <strong>{text}</strong>
      <span className={'tag ' + (decided?.decision === 'confirmed' ? 'state-answered' : clause.mode === 'formal_candidate' ? 'state-open' : '')}>
        {decided ? (decided.decision === 'confirmed' ? 'Rule confirmed' : 'Informal') :
          clause.mode === 'formal_candidate' ? 'Proposed rule, decision needed' : 'Informal unless confirmed'}</span>
    </div>
    {decided ? <p className="answer"><CheckCircle2 className="inline"/>
      {decided.decision === 'confirmed'
        ? ruleText(decided)
        : decided.reason || 'Classified as informal.'}
      <small>{decided.reviewerName}</small></p> : <>
      <div className="field-row">
        <div className="field"><label htmlFor={id + '-condition'}>Condition</label>
          <input id={id + '-condition'} value={form.condition} onChange={set('condition')} maxLength={500}
            aria-invalid={pointers.has('/condition')}/></div>
        <div className="field"><label htmlFor={id + '-consequence'}>Consequence</label>
          <input id={id + '-consequence'} value={form.consequence} onChange={set('consequence')} maxLength={500}
            aria-invalid={pointers.has('/consequence')}/></div>
      </div>
      <div className="field-row">
        <div className="field"><label htmlFor={id + '-comparator'}>Comparator</label>
          <select id={id + '-comparator'} value={form.comparator} onChange={set('comparator')}>
            {comparators.map(item => <option key={item} value={item}>{item}</option>)}</select></div>
        <div className="field-row">
          <div className="field"><label htmlFor={id + '-threshold'}>Threshold</label>
            <input id={id + '-threshold'} inputMode="decimal" value={form.threshold} onChange={set('threshold')}
              aria-invalid={pointers.has('/threshold')}/></div>
          <div className="field"><label htmlFor={id + '-unit'}>Unit</label>
            <input id={id + '-unit'} value={form.unit} onChange={set('unit')} maxLength={40}
              aria-invalid={pointers.has('/unit')}/></div>
        </div>
      </div>
      <div className="field"><label htmlFor={id + '-otherwise'}>Otherwise (optional)</label>
        <input id={id + '-otherwise'} value={form.otherwise} onChange={set('otherwise')} maxLength={500}
          aria-describedby={id + '-otherwise-help'}/>
        <small className="help-text" id={id + '-otherwise-help'}>The outcome when the condition does not hold. Leave empty
          if the clause does not say. Validation never assumes the opposite outcome.</small></div>
      {save.error && <Notice>{save.error.problem.code === 'threshold_not_in_source'
        ? 'The threshold and unit must appear in this clause or a recorded answer about it.'
        : save.error.problem.code === 'incomplete_mapping' ? 'Complete every rule field before confirming.'
        : save.error.message}</Notice>}
      <div className="actions">
        <button className="primary" disabled={save.busy} onClick={() => send('confirmed')}>Confirm rule</button>
        <button className="secondary" disabled={save.busy} onClick={() => send('informal')}>Classify as informal</button>
      </div>
    </>}
  </li>
}
