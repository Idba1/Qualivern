import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowLeft, FileBarChart } from 'lucide-react'
import type { Project, ReportPreview, ReportPreviewSummary, ReportSection, ReportTemplate, Trace } from './api'
import { label, Notice, PageTitle, useAccount, useList, useResource, useWrite } from './ui'

// M16 protected previews. D7 permits private aggregate downloads for qualifying snapshots.
const base = (project: Project) => '/projects/' + project.id
const templates: Record<ReportTemplate, string> = {
  test_summary: 'Test summary', defects: 'Defects', coverage: 'Requirement coverage', readiness: 'Release readiness',
}
const sectionState: Record<ReportSection['state'], string> = { available: 'Evidence available', stale: 'Stale', unavailable: 'Unavailable' }
const sectionReason: Record<ReportSection['reason'], string> = {
  derived: 'Derived from the records at snapshot time.', baseline_superseded: 'From a replaced baseline.',
  no_completed_run: 'No finished run on this baseline, so nothing counts as executed.',
  release_policy_required: 'No release policy is approved, so the decision is withheld.',
}
// Columns that hold stored codes rather than people's text.
const coded = new Set(['State', 'Outcome', 'Severity', 'Priority', 'Reason', 'Blocker', 'Decision'])
const dated = /^\d{4}-\d{2}-\d{2}T/
const cellText = (cell: string, column: string) =>
  !cell ? '—' : dated.test(cell) ? new Date(cell).toLocaleString() : coded.has(column) ? label(cell) : cell
// Figure keys arrive as snake or camel case codes.
const figureLabel = (key: string) => label(key.replace(/[A-Z]/g, letter => '_' + letter.toLowerCase()))
const distributionNote = 'Export and publication are disabled until the data owner approves formats, recipients and expiry.'

export function ReportList({ project }: { project: Project }) {
  const { items, fallback, controls } = useList<ReportPreviewSummary>(base(project) + '/report-previews?sort=-created_at')
  return <>
    <PageTitle title="Reports" intro="Protected previews frozen at the moment they are made. Reopening one shows what was seen then."/>
    <p className="help-text">{project.roles.includes('administrator') ? 'Your own current snapshots support a local summary for 24 hours. Publication is disabled.' : distributionNote}</p>
    <NewReport project={project}/>
    <section className="stack" aria-labelledby="history-heading">
      <h2 id="history-heading">History</h2>
      {!items ? fallback : !items.length ? <div className="panel empty"><FileBarChart/><h2>No previews</h2>
        <p>Choose a template to freeze the first preview.</p></div> : <>
        <ul className="trace-cases" aria-label="Report previews">{items.map(item => <li key={item.id}>
          <div><Link to={base(project) + '/reports/' + item.id}><strong>{item.code}</strong></Link> · {item.title}
            <p className="help-text">Baseline {item.baseline.sequence} · {item.createdBy ?? 'Former member'} · {new Date(item.createdAt).toLocaleString()}</p></div>
          <span className={'tag ' + (item.baseline.current ? 'state-open' : 'outcome-held')}>{item.baseline.current ? 'Current baseline' : 'Replaced baseline'}</span>
        </li>)}</ul>
        {controls}
      </>}
    </section>
  </>
}

function NewReport({ project }: { project: Project }) {
  const navigate = useNavigate()
  const { offline } = useAccount()
  const trace = useResource<Trace>(base(project) + '/trace')
  const [template, setTemplate] = useState<ReportTemplate>('test_summary')
  const [baselineId, setBaselineId] = useState('')
  const create = useWrite<ReportPreview>(base(project) + '/report-previews', 'POST')
  const baselines = trace.resource?.value.baselines ?? []
  async function send() {
    const saved = await create.send(baselineId ? { template, baselineId } : { template })
    if (saved) navigate(base(project) + '/reports/' + saved.value.id)
  }
  if (trace.resource && !trace.resource.value.baseline) return <Notice>Previews need an approved requirement baseline.</Notice>
  return <section className="panel stack" aria-labelledby="new-report-heading">
    <h2 id="new-report-heading">New preview</h2>
    <div className="field"><label htmlFor="report-template">Template</label>
      <select id="report-template" value={template} onChange={e => { setTemplate(e.target.value as ReportTemplate); create.clear() }}>
        {Object.entries(templates).map(([key, title]) => <option key={key} value={key}>{title}</option>)}
      </select></div>
    {baselines.length > 1 && <div className="field"><label htmlFor="report-baseline">Baseline</label>
      <select id="report-baseline" value={baselineId} onChange={e => { setBaselineId(e.target.value); create.clear() }}>
        <option value="">Current baseline</option>
        {baselines.filter(item => !item.current).map(item => <option key={item.id} value={item.id}>Baseline {item.sequence}</option>)}
      </select></div>}
    {create.error && <Notice>{create.error.problem.code === 'baseline_required'
      ? 'Previews need an approved requirement baseline.' : create.error.message}</Notice>}
    <button type="button" className="primary fit" disabled={create.busy || offline} onClick={send}>Freeze preview</button>
  </section>
}

function LocalSummary({ path, code }: { path: string; code: string }) {
  const { offline } = useAccount()
  const request = useWrite<{format:string; code:string}>(path, 'POST')
  async function save() {
    const response = await request.send({})
    if (response?.value.format !== 'qualivern-summary-v1' || response.value.code !== code) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(response.value, null, 2)], {type:'application/json'}))
    const link = document.createElement('a')
    link.href = url
    link.download = code + '.json'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <div className="stack">
    <Notice>Only your own current snapshots under 24 hours old qualify. The local JSON contains counts and source metadata. Keep it private.</Notice>
    <button className="secondary fit" disabled={offline || request.busy} onClick={save}>Save local summary</button>
    {request.error && <Notice>Summary unavailable. Check access and snapshot age.</Notice>}
  </div>
}

export function ReportDetail({ project, reportId }: { project: Project; reportId: string }) {
  const { resource, fallback } = useResource<ReportPreview>(base(project) + '/report-previews/' + encodeURIComponent(reportId))
  if (!resource) return fallback
  const report = resource.value
  return <>
    <Link className="back" to={base(project) + '/reports'}><ArrowLeft/> Reports</Link>
    <PageTitle title={report.code + ' · ' + report.title}
      intro={`Baseline ${report.baseline.sequence} · ${report.createdBy.displayName ?? 'Former member'} · ${new Date(report.createdAt).toLocaleString()}`}/>
    {report.freshness === 'baseline_superseded' && <Notice>A newer baseline has replaced the one this preview describes.</Notice>}
    {project.roles.includes('administrator') && report.baseline.current && report.canSaveLocal
      ? <LocalSummary path={base(project) + '/report-previews/' + report.id + '/exports'} code={report.code}/>
      : <p className="help-text">No score is shown. Export and publication are disabled for this preview.</p>}
    {report.sections.map(section => <section key={section.key} className="panel stack" aria-labelledby={'section-' + section.key}>
      <div className="report-head"><h2 id={'section-' + section.key}>{section.title}</h2>
        <span className={'tag ' + (section.state === 'available' ? 'state-open' : 'outcome-held')}>{sectionState[section.state]}</span></div>
      <p className="help-text">{sectionReason[section.reason]}
        {Object.entries(section.figures).map(([key, value]) => ` · ${figureLabel(key)} ${value}`).join('')}
        {section.sourceTime && ` · as of ${new Date(section.sourceTime).toLocaleString()}`}</p>
      {section.rows.length > 0 ? <div className="report-table" role="region" tabIndex={0} aria-label={section.title + ' (scrollable)'}><table aria-label={section.title}>
        <thead><tr>{section.columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead>
        <tbody>{section.rows.map((row, index) => <tr key={index}>{row.cells.map((cell, column) => <td key={column}>
          {column === 0 && row.link ? <Link to={base(project) + '/' + (row.link === 'impact'
            ? 'baselines/' + report.baseline.id + '/impact'
            : row.link === 'trace' ? 'trace?baselineId=' + report.baseline.id : row.link)}>{cell}</Link>
            : cellText(cell, section.columns[column] ?? '')}
        </td>)}</tr>)}</tbody></table></div>
        : <p className="help">Nothing recorded.</p>}
    </section>)}
    <p className="help">Snapshot hash <code>{report.contentHash.slice(0, 12)}</code></p>
  </>
}
