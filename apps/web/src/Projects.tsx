import { lazy, Suspense, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, NavLink, useLocation, useNavigate, useParams } from 'react-router'
import {
  ArrowLeft, ArrowUpRight, ChevronRight, CircleDashed, ClipboardList, FileText, Folder, GitBranch,
  Fingerprint, FolderPlus, LayoutDashboard, LockKeyhole, LogOut, Menu, Palette, PanelLeft,
  Plus, PlayCircle, RotateCw, Bug, Repeat, Gauge, FileBarChart, Search, Settings2, ShieldCheck, Users, X,
} from 'lucide-react'
import { independentPolicy, type Dashboard, type Project, type Resource, type Settings } from './api'
import { Avatar, Brand, Conflict, InputError, label, Notice, PageTitle, useAccount, useDraft, useList, useResource, useWrite } from './ui'
import { Members } from './Members'
import { NewRequirement, RequirementDetail, RequirementList } from './Requirements'
import { CaseDetail, CaseList } from './Cases'
import { ReviewDetail, ReviewQueue } from './Reviews'
import { TraceMatrix } from './Trace'
import { BaselineImpactView, ImpactDetail } from './Impact'
import { RunDetail, RunList } from './Runs'
import { DefectDetail, DefectList } from './Defects'
import { RegressionList, ScopeDetail } from './Regression'
import { Readiness } from './Readiness'
import { Execution } from './Execution'
import projectsIcon from './assets/projects.svg'
import settingsIcon from './assets/project-settings.svg'
import signOutIcon from './assets/sign-out.svg'

const ReportList = lazy(async () => ({ default: (await import('./Reports')).ReportList }))
const ReportDetail = lazy(async () => ({ default: (await import('./Reports')).ReportDetail }))

function policyName(id: string) {
  return id === independentPolicy ? 'Independent review' : 'Policy ' + id
}
function canAdminister(project: Project) {
  return project.roles.includes('member') && project.roles.includes('administrator')
}

export function Workspace({title, project, children}: {
  title: string; project?: Project; children: ReactNode
}) {
  const { session, signOut, offline } = useAccount()
  const [collapsed, setCollapsed] = useState(false)
  const drawer = useRef<HTMLDialogElement>(null)
  const { pathname } = useLocation()
  const url = '/projects/' + project?.id
  const main = useRef<HTMLElement>(null)
  const nav = <>
    <nav aria-label="Workspace" onClick={event => {
      if (drawer.current?.open && (event.target as Element).closest('a')) drawer.current.close()
    }}>
      <span className="nav-label">Workspace</span>
      <NavLink to="/projects" end aria-current={pathname === '/' ? 'page' : undefined}
        className={pathname === '/' ? 'active' : undefined}><span className="nav-icon"><img src={projectsIcon} alt=""/></span>Projects</NavLink>
      {project && <>
        <span className="nav-label">Current project</span>
        <NavLink to={url} end><LayoutDashboard/>Dashboard</NavLink>
        <NavLink to={url+'/requirements'}><FileText/>Requirements</NavLink>
        <NavLink to={url+'/cases'}><ClipboardList/>Test cases</NavLink>
        <NavLink to={url+'/trace'}><GitBranch/>Traceability</NavLink>
        <NavLink to={url+'/runs'}><PlayCircle/>Manual runs</NavLink>
        <NavLink to={url+'/defects'}><Bug/>Defects</NavLink>
        <NavLink to={url+'/regression'}><Repeat/>Regression</NavLink>
        <NavLink to={url+'/readiness'}><Gauge/>Readiness</NavLink>
        <NavLink to={url+'/execution'}><Gauge/>Execution</NavLink>
        <NavLink to={url+'/reports'}><FileBarChart/>Reports</NavLink>
        {project.roles.includes('independent_reviewer') && <NavLink to={url+'/reviews'}><ShieldCheck/>Case reviews</NavLink>}
        <NavLink to={url+'/settings'}><span className="nav-icon"><img src={settingsIcon} alt=""/></span>Project settings</NavLink>
        {canAdminister(project) && <NavLink to={url+'/members'}><Users/>Members</NavLink>}
      </>}
      <span className="nav-label">Personal</span>
      <NavLink to="/appearance" state={{ from: pathname }}><Palette/>Appearance</NavLink>
      <NavLink to="/account"><Fingerprint/>Sign-in methods</NavLink>
    </nav>
    <div className="account">
      <Avatar name={session.displayName}/><strong>{session.displayName}</strong>
      <button type="button" className="secondary" onClick={signOut}><span className="nav-icon"><img src={signOutIcon} alt=""/></span>Sign out</button>
    </div>
  </>
  useEffect(() => {
    document.title = title+' · Qualivern'
    if (drawer.current?.open) drawer.current.close()
    main.current?.focus({preventScroll: true})
    window.scrollTo({top: 0})
  }, [pathname, title])

  return <div className={'workspace' + (collapsed ? ' collapsed' : '')}>
    <aside className="sidebar">
      <Brand/>{nav}
    </aside>
    <dialog className="drawer" ref={drawer} aria-label="Main navigation">
      <div className="drawer-head">
        <Brand/><button className="icon-button" aria-label="Close menu" onClick={() => drawer.current?.close()}><X/></button>
      </div>
      {nav}
    </dialog>
    <div className="body-area">
      <header className="bar">
        <button className="icon-button desktop" aria-label="Toggle sidebar" aria-expanded={!collapsed}
          onClick={() => setCollapsed(!collapsed)}><PanelLeft/></button>
        <button className="icon-button mobile" aria-label="Open menu" onClick={() => drawer.current?.showModal()}><Menu/></button>
        <div className="crumbs">
          {title === 'Projects' ? <span>Workspace</span> : <Link to="/projects">Projects</Link>}
          {project && <><ChevronRight/><Link to={url}>{project.name}</Link></>}
          <ChevronRight/><strong>{title}</strong>
        </div>
        <Link className="icon-button" aria-label="Appearance settings" title="Appearance" to="/appearance" state={{from: pathname}}>
          <Palette/>
        </Link>
        <button className="icon-button logout" type="button" aria-label="Sign out of workspace" title="Sign out" onClick={signOut}>
          <LogOut/>
        </button>
      </header>
      <main ref={main} tabIndex={-1} className="content">
        {offline && <Notice>You’re offline. Displayed information may be out of date. Reconnect to save changes.</Notice>}
        {children}
      </main>
    </div>
  </div>
}

export function Projects() {
  const { session } = useAccount()
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('-created_at')
  const params = new URLSearchParams({sort})
  if (search) params.set('q', search)
  const path = '/projects?' + params.toString()
  return <>
    <PageTitle title="Project workspaces" intro="Open a project to view its dashboard, settings and your access.">
      {session.canCreateProject && session.governancePolicyIds.length > 0 &&
        <Link to="/projects/new" className="primary"><Plus/>New project</Link>}
    </PageTitle>
    <div className="tools">
      <form role="search" onSubmit={e => {e.preventDefault(); setSearch(query.trim())}}>
        <div className="adorned">
          <Search/><input aria-label="Search projects" type="search" placeholder="Search projects"
            value={query} onChange={e => {setQuery(e.target.value); if (!e.target.value) setSearch('')}}/>
        </div>
        <button className="secondary">Search</button>
      </form>
      <select aria-label="Sort projects" value={sort} onChange={e => setSort(e.target.value)}>
        <option value="-created_at">Newest first</option>
        <option value="created_at">Oldest first</option>
      </select>
    </div>
    {search && <button className="ghost fit" onClick={() => { setSearch(''); setQuery('') }}>
      <X/> Clear “{search}”
    </button>}
    <ProjectList path={path} filtered={!!search} key={path}/>
  </>
}

function ProjectList({ path, filtered }: { path: string; filtered: boolean }) {
  const { items, fallback, controls } = useList<Project>(path)
  if (!items) return fallback
  if (!items.length) return <div className="panel empty">
    <FolderPlus/>
    <h2>{filtered ? 'No matching projects' : 'No projects yet'}</h2>
    <p>{filtered ? 'Try a different project name.' : 'Projects will appear here when you have access.'}</p>
  </div>
  return <>
    <div className="project-list">
      {items.map(project => <Link className="project-card panel" to={'/projects/'+project.id} key={project.id}>
        <span className="icon-tile"><Folder/></span><ArrowUpRight className="open"/>
        <h2>{project.name}</h2><p>{project.description || 'No description'}</p>
        <div className="project-footer"><span>{project.roles.map(label).join(' · ')}</span><ChevronRight/></div>
      </Link>)}
    </div>
    {controls}
  </>
}

type Area = 'dashboard' | 'settings' | 'members' | 'requirements' | 'new-requirement' | 'requirement' | 'cases' | 'case'
  | 'reviews' | 'review' | 'trace' | 'baseline-impact' | 'impact' | 'runs' | 'run' | 'defects' | 'defect' | 'regression' | 'scope' | 'readiness' | 'reports' | 'report' | 'execution'
export function ProjectArea({page}: { page: Area }) {
  const { projectId, requirementId, caseId, reviewId, baselineId, impactId, runId, defectId, scopeId, reportId } = useParams()
  const resourcePath = '/projects/' + encodeURIComponent(projectId ?? '')
  const { resource, fallback } = useResource<Project>(resourcePath)
  const [updated, setUpdated] = useState<Settings>()
  const project = resource && { ...resource.value, ...updated }
  const title = {dashboard:'Dashboard', settings:'Project settings', members:'Members', requirements:'Requirements',
    'new-requirement':'New requirement', requirement:'Requirement', cases:'Test cases', case:'Test case',
    reviews:'Case reviews', review:'Case review', trace:'Traceability', 'baseline-impact':'Baseline impact',
    impact:'Impact comparison', runs:'Manual runs', run:'Manual run', defects:'Defects', defect:'Defect', regression:'Regression', scope:'Regression scope', readiness:'Release readiness', execution:'Execution', reports:'Reports', report:'Report preview'}[page]
  return <Workspace title={title} project={project}>
    <Suspense fallback={<p role="status">Loading report…</p>}>
    {!project ? fallback : project.id !== projectId
      ? <Notice>This project is unavailable.</Notice>
      : page === 'dashboard' ? <DashboardView project={project}/>
      : page === 'settings' ? <SettingsView project={project} onSave={setUpdated}/>
      : page === 'requirements' ? <RequirementList project={project}/>
      : page === 'new-requirement' ? <NewRequirement project={project}/>
      : page === 'requirement' ? <RequirementDetail project={project} requirementId={requirementId ?? ''}/>
      : page === 'cases' ? <CaseList project={project}/>
      : page === 'case' ? <CaseDetail project={project} caseId={caseId ?? ''}/>
      : page === 'reviews' ? <ReviewQueue project={project}/>
      : page === 'trace' ? <TraceMatrix project={project}/>
      : page === 'runs' ? <RunList project={project}/>
      : page === 'run' ? <RunDetail key={runId} project={project} runId={runId ?? ''}/>
      : page === 'defects' ? <DefectList project={project}/>
      : page === 'regression' ? <RegressionList project={project}/>
      : page === 'readiness' ? <Readiness project={project}/>
      : page === 'execution' ? <Execution project={project}/>
      : page === 'reports' ? <ReportList project={project}/>
      : page === 'report' ? <ReportDetail key={reportId} project={project} reportId={reportId ?? ''}/>
      : page === 'scope' ? <ScopeDetail key={scopeId} project={project} scopeId={scopeId ?? ''}/>
      : page === 'defect' ? <DefectDetail key={defectId} project={project} defectId={defectId ?? ''}/>
      : page === 'baseline-impact' ? <BaselineImpactView key={baselineId} project={project} baselineId={baselineId ?? ''}/>
      : page === 'impact' ? <ImpactDetail key={impactId} project={project} impactId={impactId ?? ''}/>
      : page === 'review' ? <ReviewDetail key={reviewId} project={project} reviewId={reviewId ?? ''}/>
      : canAdminister(project) ? <Members projectId={project.id}/>
      : <Notice>Only a project administrator can manage members.</Notice>}
    </Suspense>
  </Workspace>
}

function DashboardView({project}: {project: Project}) {
  const {resource,fallback,refresh} = useResource<Dashboard>('/projects/'+project.id+'/dashboard')
  const data = resource?.value
  const known = data?.evaluationState === 'unevaluated' || data?.evaluationState === 'evidence_available'
  return <>
    <PageTitle title={project.name} intro={project.description ?? undefined}>
      <button className="secondary" onClick={refresh}><RotateCw/>Refresh</button>
    </PageTitle>
    <div className="project-id">Project ID <code>{project.id}</code></div>
    {!data ? fallback : !known || data.projectId !== project.id ? <Notice>This dashboard is unavailable.</Notice> : <>
      <section aria-label="Quality overview" className="stats">
        <Link className="panel metric" to={'/projects/'+project.id+'/requirements'}><FileText/>Requirements<strong>{data.requirementCount}</strong></Link>
        <Link className="panel metric" to={'/projects/'+project.id+'/cases'}><ClipboardList/>Test cases<strong>{data.caseCount}</strong></Link>
        <div className="panel metric"><LockKeyhole/>Readiness score (QRS)<strong>Unavailable</strong></div>
      </section>
      <section className="panel info">
        <h2>Project status</h2>
        <p className="status"><CircleDashed/>{data.evaluationState === 'unevaluated' ? 'Unevaluated' : 'Evidence available'}</p>
        <p>Release scoring requires an approved policy.</p>
      </section>
    </>}
    <section className="panel info">
      <h2>Workspace access</h2>
      <dl>
        <div><dt>My roles</dt><dd>{project.roles.map(label).join(', ')}</dd></div>
        <div><dt>Governance</dt><dd>{policyName(project.governancePolicyId)}</dd></div>
      </dl>
      <div className="actions">
        <Link className="secondary" to={'/projects/'+project.id+'/settings'}><Settings2/>Project settings</Link>
        {canAdminister(project) && <Link className="secondary" to={'/projects/'+project.id+'/members'}><Users/>Members</Link>}
      </div>
    </section>
  </>
}

function SettingsView({ project, onSave }: { project: Project; onSave: (settings: Settings) => void }) {
  const {resource,fallback} = useResource<Settings>('/projects/'+project.id+'/settings')
  if (!resource) return fallback
  return <ProjectEditor project={project} existing={resource} onSave={onSave}/>
}

export function ProjectEditor({project, existing, onSave}: {
  project?: Project; existing?: Resource<Settings>; onSave?: (value: Settings) => void
}) {
  const navigate = useNavigate()
  const { session, offline } = useAccount()
  const [base, setBase] = useState(existing)
  const initial = base?.value
  const [name, setName] = useState(initial?.name ?? '')
  const [description, setDescription] = useState(initial?.description ?? '')
  const [policy, setPolicy] = useState(project?.governancePolicyId ?? session.governancePolicyIds[0])
  const [blank, setBlank] = useState(false)
  const [saved, setSaved] = useState(false)
  const [conflict,setConflict] = useState<Resource<Settings>>()
  const path = project ? '/projects/'+project.id+'/settings' : '/projects'
  const save = useWrite<Settings | Project>(path)
  const dirty = name !== (initial?.name ?? '') || description !== (initial?.description ?? '') ||
    (!project && policy !== session.governancePolicyIds[0])
  const release = useDraft(dirty)
  const nameInput = useRef<HTMLInputElement>(null)
  if (!project && (!session.canCreateProject || !policy)) return <Notice>You don’t have permission to create projects.</Notice>
  const editable = !project || canAdminister(project)
  const invalidName = blank || save.error?.field('name')
  const back = project ? '/projects/'+project.id : '/projects'
  function reset(values = initial) {
    setName(values?.name ?? '')
    setDescription(values?.description ?? '')
    setSaved(false)
    setBlank(false)
    save.clear()
  }
  function resolve(keep: boolean) {
    if (!conflict) return
    setBase(conflict)
    onSave?.(conflict.value)
    if (!keep) reset(conflict.value)
    setConflict(undefined)
    save.clear()
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaved(false)
    if (!name.trim()) {
      setBlank(true)
      nameInput.current?.focus()
      return
    }
    if (!editable || conflict || (project && !base?.tag)) return
    const fields = { name: name.trim(), description: description.trim() || null }
    const result = await save.send(project ? fields : {...fields, governancePolicyId:policy}, base?.tag ?? undefined, setConflict)
    if (!result) return
    if ('id' in result.value) {
      release()
      void navigate('/projects/'+result.value.id,{ replace: true })
      return
    }
    setBase(result)
    onSave?.(result.value)
    reset(result.value)
    setSaved(true)
  }

  return <div className="editor stack">
    <Link className="back" to={back}><ArrowLeft/>{project?'Back to dashboard':'Back to projects'}</Link>
    <PageTitle title={project?'Project settings':'New project'}
      intro={project ? 'View project details and the review policy.' : 'Name your workspace and choose a review policy.'}/>
    <form className="panel" onSubmit={submit} noValidate onChange={() => {setSaved(false); save.clear()}}>
      <fieldset disabled={save.busy || !editable} className="stack">
        <div className="field">
          <label htmlFor="project-name">Project name</label>
          <input id="project-name" ref={nameInput} autoComplete="off" value={name} required
            onChange={e => { setName(e.target.value); setBlank(false) }}
            aria-invalid={!!invalidName} aria-describedby={invalidName?'name-error':undefined}/>
          <InputError id="name-error">{invalidName && (blank ? 'Enter a project name.' : 'Check the project name.')}</InputError>
        </div>
        <div className="field">
          <label htmlFor="description">Description <span className="optional">(optional)</span></label>
          <textarea id="description" rows={4} value={description} onChange={e => setDescription(e.target.value)}
            aria-invalid={!!save.error?.field('description')} aria-describedby={save.error?.field('description')?'description-error':undefined}/>
          <InputError id="description-error">{save.error?.field('description') && 'Check the project description.'}</InputError>
        </div>
        <div className="field">
          {project ? <><strong>Governance</strong><p>{policyName(project.governancePolicyId)}</p></> : <>
            <label htmlFor="policy">Governance</label>
            <select id="policy" value={policy} onChange={e => setPolicy(e.target.value)}>
              {session.governancePolicyIds.map(id => <option key={id} value={id}>{policyName(id)}</option>)}
            </select>
          </>}
          {policy === independentPolicy && <p className="hint"><ShieldCheck/>Authors cannot approve their own work.</p>}
        </div>
      </fieldset>
      {conflict && <Conflict review={() => resolve(true)} discard={() => resolve(false)}>
        <strong>{conflict.value.name}</strong><p>{conflict.value.description || 'No description'}</p>
      </Conflict>}
      {!conflict && save.error && <Notice>{save.error.message}</Notice>}
      {saved && <Notice ok>Project settings saved.</Notice>}
      {!editable && <p>Only project administrators can edit these settings.</p>}
      {editable && <div className="form-actions">
        {project
          ? <button type="button" className="secondary" onClick={() => reset()} disabled={save.busy || !dirty || !!conflict}>Discard edits</button>
          : <button type="button" className="secondary" onClick={() => {release(); void navigate('/projects')}} disabled={save.busy}>Cancel</button>}
        <button className="primary" disabled={save.busy || offline || !!conflict || !!project && (!dirty || !base?.tag)}>
          {save.busy ? 'Saving…' : project ? 'Save changes' : 'Create project'}
        </button>
      </div>}
    </form>
  </div>
}
