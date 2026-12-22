import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  Archive, ArrowLeft, ChevronRight, ClipboardList, FlaskConical, History, Pencil, Plus, Quote, ShieldCheck, Trash2, X,
} from 'lucide-react'
import {
  caseCategories, priorities, ruleText, type CaseCategory, type CaseInput, type CaseSummary, type Claim, type FindingClass,
  type FrozenClause, type Generation, type Project, type Requirement, type Resource, type TestCase, type Validation,
  type ValidationSummary, type CaseReviewDetail,
} from './api'
import { label, Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'

const base = (project: Project) => '/projects/' + project.id
const isAuthor = (project: Project) => project.roles.includes('author')
const originLabel = { rule_example: 'Rule example', criterion: 'Acceptance criterion', edited: 'Edited', rebased: 'Rebased' } as const
const skipLabel = {
  step_required: 'Held: enter a step size for this rule',
  model_route_required: 'Skipped: needs an approved model route (D3)',
  partition_not_applicable: 'Skipped: no partition of this kind for the comparator',
  duplicate: 'Already generated',
} as const

/** FR-M03.01 and FR-M03.03: generate from the approved revision only. */
export function GeneratePanel({ project, requirement }: { project: Project; requirement: Requirement }) {
  const { offline } = useAccount()
  const approved = requirement.revisions.find(item => item.revision === requirement.approvedRevision)
  const [categories, setCategories] = useState<CaseCategory[]>(['functional', 'negative', 'boundary'])
  const [steps, setSteps] = useState<Record<string, string>>({})
  const [result, setResult] = useState<Generation>()
  const generate = useWrite<Generation>(base(project) + '/generations', 'POST')
  const { resource } = useResource<{ frozenClauses: FrozenClause[]; body: string; criteria: string[] }>(
    approved ? base(project) + '/requirements/' + requirement.id + '/versions/' + approved.revision : '')
  if (!approved || !isAuthor(project)) return null
  const rules = (resource?.value.frozenClauses ?? []).filter(c => c.ruleDecision?.decision === 'confirmed')
  const toggle = (item: CaseCategory) => {
    setCategories(categories.includes(item) ? categories.filter(c => c !== item) : [...categories, item]); generate.clear()
  }
  async function send() {
    const chosen = Object.fromEntries(Object.entries(steps).filter(([, v]) => v.trim()).map(([k, v]) => [k, v.trim()]))
    const saved = await generate.send({ requirementId: requirement.id, versionId: approved!.id,
      categories: caseCategories.filter(c => categories.includes(c)), steps: chosen })
    if (saved) setResult(saved.value)
  }
  const code = generate.error?.problem.code
  return <section className="panel stack" aria-labelledby="generate-heading">
    <h2 id="generate-heading"><FlaskConical className="inline"/>Generate test cases</h2>
    <p className="help">Cases come from revision {approved.revision} only: rule examples from confirmed rules and
      functional cases from acceptance criteria. No AI model is used, so edge cases stay unavailable.</p>
    <fieldset className="checks">
      <legend>Categories</legend>
      {caseCategories.map(item => <label key={item} className="check">
        <input type="checkbox" checked={categories.includes(item)} onChange={() => toggle(item)}/>{label(item)}
      </label>)}
    </fieldset>
    {rules.map(clause => <div className="field" key={clause.id}>
      <label htmlFor={'step-' + clause.id}>Step size for “{clause.ruleDecision!.condition} {clause.ruleDecision!.comparator}{' '}
        {clause.ruleDecision!.threshold} {clause.ruleDecision!.unit}”</label>
      <input id={'step-' + clause.id} inputMode="decimal" placeholder={'For example 1 ' + clause.ruleDecision!.unit}
        value={steps[clause.id] ?? ''} onChange={e => { setSteps({ ...steps, [clause.id]: e.target.value }); generate.clear() }}/>
      <small className="help-text">The smallest meaningful change, for example 1 for whole units. Without it, this rule is held.</small>
    </div>)}
    {generate.error && <Notice>{code === 'source_not_approved' ? 'This revision is no longer approved. Refresh the page.'
      : code === 'step_without_rule' ? 'A step size was given for a clause without a confirmed rule.'
      : generate.error.message}</Notice>}
    {result && <GenerationResult project={project} generation={result}/>}
    <div className="form-actions">
      <span/>
      <button className="primary" disabled={generate.busy || offline || !categories.length} onClick={send}>
        <Plus/>{generate.busy ? 'Generating…' : 'Generate'}</button>
    </div>
  </section>
}

function GenerationResult({ project, generation }: { project: Project; generation: Generation }) {
  return <div className="stack" role="status">
    <Notice ok>{generation.cases.length ? `${generation.cases.length} draft case${generation.cases.length > 1 ? 's' : ''} created.`
      : 'No new cases were created.'} Draft cases are not executed or approved.</Notice>
    <dl className="meta">{generation.categories.map(item =>
      <div key={item}><dt>{label(item)}</dt><dd>{generation.coverage[item] ?? 0}</dd></div>)}</dl>
    {generation.cases.length > 0 && <ul className="criteria">{generation.cases.map(item =>
      <li key={item.id}><Link to={base(project) + '/cases/' + item.id}>{item.code} · {item.title}</Link></li>)}</ul>}
    {generation.skipped.length > 0 && <ul className="criteria">{generation.skipped.map((item, index) =>
      <li key={index}>{item.category ? label(item.category) + ': ' : ''}{skipLabel[item.reason]}{item.caseCode ? ' as ' + item.caseCode : ''}</li>)}</ul>}
  </div>
}

/** FR-M03.06. */
export function CaseList({ project }: { project: Project }) {
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('active')
  const params = new URLSearchParams({ sort: '-created_at' })
  if (search) params.set('q', search)
  if (category) params.set('category', category)
  if (status === 'archived') params.set('archived', 'true')
  if (status === 'approved') params.set('approvedOnly', 'true')
  const path = base(project) + '/cases?' + params.toString()
  const filtered = !!(search || category || status !== 'active')
  return <>
    <PageTitle title="Test cases" intro="Filter by Approved to see only current, independently approved case revisions."/>
    <div className="tools wrap">
      <form role="search" onSubmit={e => { e.preventDefault(); setSearch(query.trim()) }}>
        <div className="adorned">
          <input aria-label="Search test cases" type="search" placeholder="Search ID or title" value={query}
            onChange={e => { setQuery(e.target.value); if (!e.target.value) setSearch('') }}/>
        </div>
        <button className="secondary">Search</button>
      </form>
      <select aria-label="Filter by category" value={category} onChange={e => setCategory(e.target.value)}>
        <option value="">All categories</option>
        {caseCategories.map(item => <option key={item} value={item}>{label(item)}</option>)}
      </select>
      <select aria-label="Filter by status" value={status} onChange={e => setStatus(e.target.value)}>
        <option value="active">Active</option>
        <option value="approved">Approved</option>
        <option value="archived">Archived</option>
      </select>
    </div>
    {filtered && <button className="ghost fit" onClick={() => { setQuery(''); setSearch(''); setCategory(''); setStatus('active') }}>
      <X/> Clear filters</button>}
    <CaseRows project={project} path={path} filtered={filtered} key={path}/>
  </>
}

function CaseRows({ project, path, filtered }: { project: Project; path: string; filtered: boolean }) {
  const { items, fallback, controls } = useList<CaseSummary>(path)
  if (!items) return fallback
  if (!items.length) return <div className="panel empty">
    <ClipboardList/>
    <h2>{filtered ? 'No matching test cases' : 'No test cases yet'}</h2>
    <p>{filtered ? 'Change or clear the filters.' : 'Generate cases from an approved requirement.'}</p>
  </div>
  return <>
    <ul className="record-list" aria-label="Test cases">
      {items.map(item => <li key={item.id}>
        <Link className="panel record" to={base(project) + '/cases/' + item.id}>
          <span className="record-code">{item.code}<small>{item.requirementCode} · Revision {item.revision}</small></span>
          <span className="record-title">{item.title}</span>
          <span className="tags">
            <span className="tag">{label(item.category)}</span>
            <span className="tag">{originLabel[item.origin]}</span>
            {item.priority && <span className={'tag priority-' + item.priority}>{label(item.priority)}</span>}
            {item.archived && <span className="tag">Archived</span>}
          </span>
          <ChevronRight className="open"/>
        </Link>
      </li>)}
    </ul>
    {controls}
  </>
}

export function CaseDetail({ project, caseId }: { project: Project; caseId: string }) {
  const path = base(project) + '/cases/' + encodeURIComponent(caseId)
  const { resource, fallback, refresh } = useResource<TestCase>(path)
  const [local, setLocal] = useState<Resource<TestCase>>()
  const [editing, setEditing] = useState(false)
  const current = local && resource && local.value.id === resource.value.id ? local : resource
  if (!current) return fallback
  const value = current.value
  if (value.projectId !== project.id) return <Notice>This test case is unavailable.</Notice>
  const head = value.head
  const writable = isAuthor(project) && !value.archivedAt
  const saved = (next: Resource<TestCase>) => { setLocal(next); setEditing(false) }
  return <div className="stack">
    <Link className="back" to={base(project) + '/cases'}><ArrowLeft/>Back to test cases</Link>
    <PageTitle title={value.code + ' · ' + head.title}
      intro={`Revision ${head.revision} · ${label(head.category)} · ${originLabel[head.origin]} · from ${value.requirementCode} revision ${head.sourceRevision}`}>
      {writable && !editing && <button className="secondary" onClick={() => setEditing(true)}><Pencil/>Edit</button>}
    </PageTitle>
    <section className="panel info" aria-label="Case status">
      <p className="status">{value.archivedAt ? <Archive/> : <ClipboardList/>}
        {value.archivedAt ? 'Archived ' + new Date(value.archivedAt).toLocaleString() : label(value.reviewState)}</p>
      <p className="help">Generated {new Date(value.generation.createdAt).toLocaleString()} by {value.generation.method} without a model.
        No execution has been recorded.</p>
    </section>
    {!editing && value.approvedSourceRevision !== null && value.approvedSourceRevision !== head.sourceRevision &&
      <RebaseCase project={project} existing={current} writable={writable} onRebased={saved}/>}
    {editing
      ? <CaseEditor project={project} existing={current} onSaved={saved} onCancel={() => setEditing(false)}/>
      : <CaseBody value={value}/>}
    {!editing && <ValidationPanel project={project} value={value} key={head.id}
      onValidated={latestValidation => setLocal({ ...current, value: { ...value, latestValidation } })}
      reload={() => { setLocal(undefined); refresh() }}/>}
    {!editing && value.reviews.length > 0 && <section className="panel stack">
      <h2>Review history</h2>
      <ol className="history">{value.reviews.map(item => <li key={item.id}>
        <Link to={base(project) + '/reviews/' + item.id}>
          Revision {item.caseRevision} · {label(item.state)}{!item.current && ' · historical'}
        </Link>
        {item.decision && <p>{item.decision.reviewerName} · {item.decision.reason}</p>}
      </li>)}</ol>
    </section>}
    {!editing && writable && <ArchiveCase project={project} existing={current} onArchived={saved} reload={refresh}/>}
    <section className="panel stack" aria-labelledby="case-history">
      <h2 id="case-history"><History className="inline"/>Revision history</h2>
      <ol className="history">{value.revisions.map(item => <li key={item.id}>
        <span className="answer">Revision {item.revision} · {item.title} <span className="tag">{originLabel[item.origin]}</span>
          <small>{new Date(item.createdAt).toLocaleString()}</small></span>
      </li>)}</ol>
    </section>
  </div>
}

function CaseBody({ value }: { value: TestCase }) {
  const head = value.head
  return <section className="panel stack" aria-labelledby="case-steps">
    <dl className="meta">
      <div><dt>Priority</dt><dd>{head.priority ? label(head.priority) : 'Not set'}</dd></div>
      <div><dt>Preconditions</dt><dd>{head.preconditions || 'None'}</dd></div>
      <div><dt>Content hash</dt><dd><code>{head.contentHash.slice(0, 16)}</code></dd></div>
    </dl>
    <h2 id="case-steps">Steps</h2>
    <ol className="questions">{head.steps.map(step => <li key={step.ordinal} className="question">
      <strong>{step.ordinal}. {step.action}</strong>
      {step.testData.length > 0 && <p>{step.testData.map(item => item.name + ': ' + item.value).join(' · ')}</p>}
      <p>Expected: {step.assertion.expected}</p>
      {step.assertion.sources.map(source => <p className="answer" key={source.clauseId + source.start}>
        <Quote className="inline"/>“{source.text}”<small>{label(source.kind)} source</small></p>)}
    </li>)}</ol>
  </section>
}

type StepDraft = CaseInput['steps'][number]
// Only offer a claim when the single test input specifies an exact number and unit.
function ClaimEditor({ step, index, onChange }: {
  step: StepDraft; index: number; onChange: (claim?: Claim) => void
}) {
  if (step.testData.length !== 1) return null
  const [, value, unit] = /^(-?[0-9]{1,12}(?:\.[0-9]{1,6})?)\s+(.{1,40})$/.exec(step.testData[0]!.value.trim()) ?? []
  if (!value || !unit) return <small>Use a number and unit, such as 3 seconds, to check a rule outcome.</small>
  return <div className="field">
    <label htmlFor={'claim-' + index}>Rule outcome for {value} {unit}</label>
    <select id={'claim-' + index} value={step.claim?.expects ?? ''} onChange={e => {
      const expects = e.target.value as Claim['expects'] | ''
      onChange(expects ? { value, unit, expects } : undefined)
    }}>
      <option value="">No new claim</option>
      <option value="consequence">Expect the consequence</option>
      <option value="otherwise">Expect the alternative outcome</option>
      <option value="not_consequence">Do not expect the consequence</option>
    </select>
    <small className="help-text">Choose the outcome stated in your expected result. Without a new claim,
      changing the input or result removes the previous claim.</small>
  </div>
}

const toInput = (value: TestCase): CaseInput => ({
  title: value.head.title, priority: value.head.priority, preconditions: value.head.preconditions,
  steps: value.head.steps.map(step => ({ action: step.action, testData: step.testData, expected: step.assertion.expected,
    sourceClauseIds: [...new Set(step.assertion.sources.map(s => s.clauseId))] })),
})

function CaseEditor({ project, existing, onSaved, onCancel }: {
  project: Project; existing: Resource<TestCase>; onSaved: (next: Resource<TestCase>) => void; onCancel: () => void
}) {
  const initial = toInput(existing.value)
  const [form, setForm] = useState(initial)
  const [base_, setBase] = useState(existing)
  const save = useWrite<TestCase>(base(project) + '/cases/' + existing.value.id + '/versions', 'POST')
  const dirty = JSON.stringify(form) !== JSON.stringify(initial)
  const release = useDraft(dirty)
  const update = (patch: Partial<CaseInput>) => { setForm({ ...form, ...patch }); save.clear() }
  const setStep = (index: number, patch: Partial<StepDraft>) =>
    update({ steps: form.steps.map((step, i) => i === index ? { ...step, ...patch } : step) })
  const sources = existing.value.head.steps.flatMap(s => s.assertion.sources)
  const valid = form.title.trim() && form.steps.length && form.steps.every(s => s.action.trim() && s.expected.trim())
  async function submit() {
    const payload: CaseInput = { title: form.title.trim(), priority: form.priority,
      preconditions: form.preconditions?.trim() || null,
      steps: form.steps.map(s => ({ ...s, action: s.action.trim(), expected: s.expected.trim() })) }
    const saved = await save.send(payload, base_.tag ?? undefined, remote => setBase(remote))
    if (saved) { release(); onSaved(saved) }
  }
  return <section className="panel stack" aria-labelledby="case-edit">
    <h2 id="case-edit">Edit as revision {existing.value.head.revision + 1}</h2>
    <p className="help">Saving creates a successor. The current revision stays unchanged.</p>
    <div className="field-row">
      <div className="field"><label htmlFor="case-title">Title</label>
        <input id="case-title" value={form.title} maxLength={200} onChange={e => update({ title: e.target.value })}/></div>
      <div className="field"><label htmlFor="case-priority">Priority</label>
        <select id="case-priority" value={form.priority ?? ''} onChange={e => update({ priority: (e.target.value || null) as CaseInput['priority'] })}>
          <option value="">Not set</option>
          {priorities.map(item => <option key={item} value={item}>{label(item)}</option>)}
        </select></div>
    </div>
    <div className="field"><label htmlFor="case-pre">Preconditions</label>
      <textarea id="case-pre" rows={2} value={form.preconditions ?? ''} onChange={e => update({ preconditions: e.target.value })}/></div>
    <ol className="questions">{form.steps.map((step, index) => <li key={index} className="question">
      <div className="question-head"><strong>Step {index + 1}</strong>
        {form.steps.length > 1 && <button className="ghost danger" aria-label={'Remove step ' + (index + 1)}
          onClick={() => update({ steps: form.steps.filter((_, i) => i !== index) })}><Trash2/></button>}</div>
      <div className="field"><label htmlFor={'action-' + index}>Action</label>
        <input id={'action-' + index} value={step.action} onChange={e => setStep(index, { action: e.target.value })}/></div>
      {step.testData.map((item, d) => <div className="field" key={d}><label htmlFor={`data-${index}-${d}`}>{item.name}</label>
        <input id={`data-${index}-${d}`} value={item.value} onChange={e => setStep(index, {
          claim: undefined, testData: step.testData.map((x, j) => j === d ? { ...x, value: e.target.value } : x) })}/></div>)}
      <div className="field"><label htmlFor={'expected-' + index}>Expected result</label>
        <input id={'expected-' + index} value={step.expected} onChange={e => setStep(index, { expected: e.target.value, claim: undefined })}/></div>
      <ClaimEditor step={step} index={index} onChange={claim => setStep(index, { claim })}/>
      <p className="help">Cites {step.sourceClauseIds.map(id => '“' + (sources.find(s => s.clauseId === id)?.text ?? id) + '”').join(', ')}</p>
    </li>)}</ol>
    {save.error && <Notice>{save.error.status === 412 ? 'Someone saved a newer revision. Your edits are kept; save again to replace it.'
      : save.error.problem.code === 'no_change' ? 'Nothing changed.' : save.error.message}</Notice>}
    <div className="form-actions">
      <button className="secondary" onClick={() => { release(); onCancel() }}>Cancel</button>
      <button className="primary" disabled={save.busy || !dirty || !valid} onClick={submit}>{save.busy ? 'Saving…' : 'Save revision'}</button>
    </div>
  </section>
}

function ArchiveCase({ project, existing, onArchived, reload }: {
  project: Project; existing: Resource<TestCase>; onArchived: (next: Resource<TestCase>) => void; reload: () => void
}) {
  const [confirming, setConfirming] = useState(false)
  const archive = useWrite<TestCase>(base(project) + '/cases/' + existing.value.id + '/archives', 'POST')
  async function send() {
    const saved = await archive.send({}, existing.tag ?? undefined)
    if (saved) onArchived(saved)
  }
  return <section className="panel stack" aria-label="Archive">
    {!confirming ? <button className="ghost danger fit" onClick={() => setConfirming(true)}><Archive/>Archive case</button> : <>
      <p>Archive {existing.value.code}? It leaves the active list. Every revision and citation stays in history.</p>
      {archive.error && <Notice>{archive.error.status === 412 ? 'This case changed. Reload before archiving.' : archive.error.message}</Notice>}
      <div className="actions">
        <button className="secondary" onClick={() => { setConfirming(false); archive.clear() }}>Cancel</button>
        {archive.error?.status === 412 && <button className="secondary" onClick={reload}>Reload</button>}
        <button className="primary" disabled={archive.busy} onClick={send}><Archive/>Archive</button>
      </div>
    </>}
  </section>
}

const outcomeLabel = { blocked: 'Blocked', held: 'Held for a person', clear: 'No blocking findings' } as const
const classLabel: Record<FindingClass, string> = {
  structural: 'Structural blocker', unsupported: 'Unsupported', contradicted: 'Contradicted',
  held: 'Held for a person', supported: 'Supported',
}
const classTag: Record<FindingClass, string> = {
  structural: 'finding-blocking', unsupported: 'finding-blocking', contradicted: 'finding-blocking',
  held: 'state-open', supported: 'state-answered',
}
const reasonLabel: Record<string, string> = {
  validation_pending: 'Validation pending. The verifier was unavailable. Run validation again before review.',
  no_steps: 'The case has no steps.',
  step_order: 'Steps are not numbered 1, 2, 3 in order.',
  missing_expected: 'The step has no expected result.',
  missing_source: 'The expected result cites no clause.',
  invalid_claim: 'The claimed input value is not a number.',
  citation_mismatch: 'The cited text or span no longer matches the frozen clause.',
  value_not_in_source: 'The expected result uses a value that no cited clause or rule contains.',
  no_alternative_outcome: 'It claims an outcome for when the rule does not hold, but the rule states none.',
  rule_contradicts: 'The confirmed rule gives a different outcome for this input.',
  stale_source: 'The case cites a revision that is no longer the approved one.',
  one_way_rule: 'The rule states no outcome for when it does not hold. A person must interpret it.',
  rule_not_confirmed: 'The cited clause has no confirmed rule. A person must interpret it.',
  unit_mismatch: 'The claimed unit differs from the rule unit. Values are never converted.',
  input_mismatch: 'The claim needs one matching value and unit in the test data.',
  conflicting_sources: 'Cited rules disagree for this input.',
  not_representable: 'This expected result has no checkable claim. A person must interpret it.',
  rule_agrees: 'The confirmed rule gives this outcome for this input.',
  verbatim_criterion: 'It restates the cited acceptance criterion exactly.',
}
const expectsLabel: Record<string, string> = {
  consequence: 'the consequence', otherwise: 'the alternative outcome', not_consequence: 'not the consequence',
}

/** FR-M04.01 to FR-M04.05: deterministic findings by assertion. Findings never approve. */
function ValidationPanel({ project, value, onValidated, reload }: {
  project: Project; value: TestCase; onValidated: (attempt: ValidationSummary) => void; reload: () => void
}) {
  const { offline } = useAccount()
  const casePath = base(project) + '/cases/' + value.id
  const latest = value.latestValidation
  const [created, setCreated] = useState<Validation>()
  const [selected, setSelected] = useState<string>()
  const [showHistory, setShowHistory] = useState(false)
  const run = useWrite<Validation>(casePath + '/validations', 'POST')
  const shownId = selected ?? latest?.id
  const showCreated = !selected && created?.id === shownId
  const fetched = useResource<Validation>(shownId && !showCreated ? base(project) + '/validations/' + shownId : '')
  const history = useResource<{ items: ValidationSummary[] }>(showHistory ? casePath + '/validations' : '')
  const shown = showCreated ? created : fetched.resource?.value
  const newest = history.resource?.value.items[0] ?? latest
  const current = newest?.current && newest.caseVersionId === value.head.id && (shown?.id !== newest.id || shown.current)
  const canRun = isAuthor(project) && !value.archivedAt
  async function send() {
    const result = await run.send({ caseVersionId: value.head.id })
    if (!result) return
    setCreated(result.value)
    onValidated(result.value)
    setSelected(undefined)
    if (showHistory) history.refresh()
  }
  const code = run.error?.problem.code
  return <section className="panel stack" aria-labelledby="validation-heading">
    <h2 id="validation-heading"><ShieldCheck className="inline"/>Validation</h2>
    <p className="help">Checks each expected result against the confirmed rules and the text it cites. No AI model is
      used. Findings never approve a case. An independent reviewer decides.</p>
    {!latest && <p>Not validated yet.</p>}
    {shown ? <ValidationResult validation={shown}/> : shownId && fetched.fallback}
    {run.error && <Notice>{code === 'case_version_not_current' ? 'This case has a newer revision. Reload the case.'
      : code === 'case_archived' ? 'Archived cases cannot be validated.' : run.error.message}</Notice>}
    <div className="actions">
      {(code === 'case_version_not_current' || code === 'case_archived') && <button className="secondary"
        onClick={reload}>Reload case</button>}
      {canRun && <button className="primary" disabled={run.busy || offline || current} onClick={send}>
        <ShieldCheck/>{run.busy ? 'Validating…' : latest ? 'Validate again' : 'Validate'}</button>}
      {latest && <button className="secondary" aria-expanded={showHistory} onClick={() => setShowHistory(!showHistory)}>
        <History/>{showHistory ? 'Hide attempts' : 'All attempts'}</button>}
    </div>
    {canRun && current && <small className="help-text">The latest attempt already covers this revision and its sources.</small>}
    {canRun && current && value.reviewState === 'draft' && shown && shown.current && shown.id === newest?.id &&
      <SubmitReview project={project} validation={shown} reload={reload}/>}
    {showHistory && (history.resource ? <ol className="history" aria-label="Validation attempts">
      {history.resource.value.items.map(item => <li key={item.id}>
        <button className="ghost" aria-current={item.id === shownId} onClick={() => setSelected(item.id)}>
          Attempt {item.attempt} · revision {item.caseRevision} · {outcomeLabel[item.outcome]}{item.current ? '' : ' · out of date'}
        </button>
      </li>)}</ol> : history.fallback)}
  </section>
}

function SubmitReview({ project, validation, reload }: { project: Project; validation: Validation; reload: () => void }) {
  const { offline } = useAccount()
  const navigate = useNavigate()
  const submit = useWrite<CaseReviewDetail>(base(project) + '/validations/' + validation.id + '/submissions', 'POST')
  if (validation.outcome === 'blocked') return <p>Correct the blockers and validate a new revision before submitting.</p>
  if (validation.findings.some(item => item.reasonCode === 'stale_source')) return <p>Generate a case from the approved source before submitting.</p>
  const held = validation.outcome === 'held'
  async function send() {
    const result = await submit.send({ caseVersionId: validation.caseVersionId })
    if (result) await navigate(base(project) + '/reviews/' + result.value.review.id)
  }
  return <div className="stack">
    <p>{held ? 'A reviewer can assess held findings and request changes. This revision cannot be approved.'
      : 'Send this revision and its validation evidence for independent review.'}</p>
    {submit.error && <Notice>{submit.error.status === 409 ? 'The case or its review status changed. Reload to check eligibility.'
      : submit.error.message}</Notice>}
    <div className="actions">
      <button className="primary" disabled={offline || submit.busy} onClick={send}>
        {held ? 'Submit for assessment' : 'Submit for review'}</button>
      {submit.error && <button className="secondary" onClick={reload}>Reload case</button>}
    </div>
  </div>
}

export function ValidationResult({ validation }: { validation: Validation }) {
  return <div className="stack" aria-live="polite">
    <p className="answer"><span className={'tag outcome-' + validation.outcome}>{outcomeLabel[validation.outcome]}</span>
      Attempt {validation.attempt} on revision {validation.caseRevision} · {validation.method}
      {validation.requestedByName ? ' by ' + validation.requestedByName : ''} · {new Date(validation.createdAt).toLocaleString()}</p>
    {!validation.current && <Notice>This attempt is out of date. The case, approved source, rules or verifier changed.
      This attempt cannot clear the current revision.</Notice>}
    <ol className="questions">{validation.findings.map(item => <li key={item.ordinal} className="question">
      <div className="question-head"><strong>{item.step ? 'Step ' + item.step : 'Case structure'}</strong>
        <span className={'tag ' + classTag[item.class]}>{classLabel[item.class]}</span></div>
      <p>{reasonLabel[item.reasonCode] ?? label(item.reasonCode)}</p>
      {item.evidence.expected && <p>Expected at validation: {item.evidence.expected}</p>}
      {item.evidence.sources?.map(source => <p className="answer" key={source.clauseId}>
        <Quote className="inline"/>“{source.text}”
        <small>{label(source.kind)} source{source.start != null && ' · span ' + source.start + '–' + source.end}</small>
      </p>)}
      {item.evidence.claim && <p className="answer">Claim: {item.evidence.claim.value} {item.evidence.claim.unit} expects
        {' ' + (expectsLabel[item.evidence.claim.expects] ?? item.evidence.claim.expects)}</p>}
      {item.evidence.testData?.map((data, index) => <p key={index}>{data.name}: {data.value}</p>)}
      {item.evidence.rules?.map((rule, index) => <p className="answer" key={index}>Rule: {ruleText(rule)}
        {rule.holds !== undefined && <small>Condition {rule.holds ? 'holds' : 'does not hold'} for the claim</small>}</p>)}
      {item.evidence.values && <p className="answer">Values without a source: {item.evidence.values.join(', ')}</p>}
    </li>)}</ol>
    <p className="help">AI advice: disabled until a model route is approved.</p>
  </div>
}

/** FR-M06.05: move a stale case onto the approved revision. Grants no eligibility. */
function RebaseCase({ project, existing, writable, onRebased }: {
  project: Project; existing: Resource<TestCase>; writable: boolean; onRebased: (next: Resource<TestCase>) => void
}) {
  const { offline } = useAccount()
  const value = existing.value
  const rebase = useWrite<TestCase>(base(project) + '/cases/' + value.id + '/rebases', 'POST')
  async function send() {
    const saved = await rebase.send({ caseVersionId: value.head.id }, existing.tag ?? undefined)
    if (saved) onRebased(saved)
  }
  const code = rebase.error?.problem.code
  return <section className="panel stack" aria-labelledby="rebase-heading">
    <h2 id="rebase-heading">Out of date</h2>
    <p>This case cites {value.requirementCode} revision {value.head.sourceRevision}, but revision {value.approvedSourceRevision} is
      now approved. Its validation and approval no longer count.</p>
    {writable && <p className="help">Rebasing creates a new revision that cites the approved revision. Unchanged clauses move
      automatically. Changed clauses move only after an independent reviewer reconciles them. Validate and submit it again afterwards.</p>}
    {rebase.error && <Notice>{code === 'reconciliation_required'
      ? 'A cited clause changed. An independent reviewer must reconcile it on the Traceability page first.'
      : code === 'source_removed' ? 'A step has no remaining source in the approved revision. Edit or archive the case instead.'
      : rebase.error.message}</Notice>}
    {writable && <div className="actions"><button className="primary" disabled={rebase.busy || offline} onClick={send}>
      {rebase.busy ? 'Rebasing…' : 'Rebase onto revision ' + value.approvedSourceRevision}</button></div>}
  </section>
}
