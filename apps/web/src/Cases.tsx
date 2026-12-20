import { useState } from 'react'
import { Link } from 'react-router'
import {
  Archive, ArrowLeft, ChevronRight, ClipboardList, FlaskConical, History, Pencil, Plus, Quote, Trash2, X,
} from 'lucide-react'
import {
  caseCategories, priorities, type CaseCategory, type CaseInput, type CaseSummary, type FrozenClause, type Generation,
  type Project, type Requirement, type Resource, type TestCase,
} from './api'
import { label, Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'

const base = (project: Project) => '/projects/' + project.id
const isAuthor = (project: Project) => project.roles.includes('author')
const originLabel = { rule_example: 'Rule example', criterion: 'Acceptance criterion', edited: 'Edited' } as const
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
  const [archived, setArchived] = useState(false)
  const params = new URLSearchParams({ sort: '-created_at' })
  if (search) params.set('q', search)
  if (category) params.set('category', category)
  if (archived) params.set('archived', 'true')
  const path = base(project) + '/cases?' + params.toString()
  const filtered = !!(search || category || archived)
  return <>
    <PageTitle title="Test cases" intro="Draft cases generated from approved requirements. Generation never counts as execution or approval."/>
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
      <select aria-label="Filter by status" value={archived ? 'archived' : 'active'} onChange={e => setArchived(e.target.value === 'archived')}>
        <option value="active">Active</option>
        <option value="archived">Archived</option>
      </select>
    </div>
    {filtered && <button className="ghost fit" onClick={() => { setQuery(''); setSearch(''); setCategory(''); setArchived(false) }}>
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
        {value.archivedAt ? 'Archived ' + new Date(value.archivedAt).toLocaleString() : 'Draft'}</p>
      <p className="help">Generated {new Date(value.generation.createdAt).toLocaleString()} by {value.generation.method} without a model.
        Not executed, validated or approved.</p>
    </section>
    {editing
      ? <CaseEditor project={project} existing={current} onSaved={saved} onCancel={() => setEditing(false)}/>
      : <CaseBody value={value}/>}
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
          testData: step.testData.map((x, j) => j === d ? { ...x, value: e.target.value } : x) })}/></div>)}
      <div className="field"><label htmlFor={'expected-' + index}>Expected result</label>
        <input id={'expected-' + index} value={step.expected} onChange={e => setStep(index, { expected: e.target.value })}/></div>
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
