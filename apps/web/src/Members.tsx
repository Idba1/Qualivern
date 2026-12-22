import { useState } from 'react'
import { ArrowLeft, Pencil, UserRoundMinus } from 'lucide-react'
import { Link } from 'react-router'
import type { Membership, Resource } from './api'
import { Avatar, label, Notice, PageTitle, useAccount, useList, useDraft, useResource, useWrite } from './ui'

function editable(member: Membership, userId: string) {
  return member.userId !== userId && member.state === 'active' && member.roles.includes('member')
    && member.roles.every(role => (grants as readonly string[]).includes(role))
}
// Local policy: one extra role at most. Authors cannot approve, so author and reviewer never combine,
// and authors and reviewers cannot test (D2), so the tester role stands alone too.
const grants = ['member', 'author', 'independent_reviewer', 'tester', 'operator', 'integrator'] as const
type Grant = typeof grants[number]
const grantOf = (member: Membership): Grant =>
  member.roles.includes('author') ? 'author' : member.roles.includes('independent_reviewer') ? 'independent_reviewer'
    : member.roles.includes('tester') ? 'tester' : member.roles.includes('operator') ? 'operator' : member.roles.includes('integrator') ? 'integrator' : 'member'
export function Members({ projectId }: { projectId: string }) {
  const {session} = useAccount()
  const path = '/projects/' + projectId + '/memberships'
  const { items, fallback, controls, reload } = useList<Membership>(path)
  const [selected, select] = useState<string>()
  const [notice, notify] = useState('')
  const current = useResource<Membership>(selected ? path+'/'+selected : '')
  function finish(saved: boolean) {
    select(undefined)
    if (saved) {
      notify('Membership updated.')
      reload()
    }
  }
  return <>
    <Link className="back" to={'/projects/'+projectId}><ArrowLeft/>Back to dashboard</Link>
    <PageTitle title="Members" intro="Review project access and update eligible members."/>
    {notice && <Notice ok>{notice}</Notice>}
    {selected ? current.resource ?
      <EditMember key={selected} path={path+'/'+selected} original={current.resource} finish={finish}/>
      : <div className="stack">{current.fallback}<button className="secondary fit" onClick={() => finish(false)}>Back to members</button></div>
    : !items ? fallback : <>
      <ul className="panel member-list">
        {items.length === 0 && <li>No members found.</li>}
        {items.map(person => <li key={person.id}>
          <Avatar name={person.displayName}/>
          <div>
            <strong>{person.displayName}{person.userId === session.userId && ' (you)'}</strong>
            <p>{person.state === 'revoked' ? 'Access revoked' : person.roles.map(label).join(', ')}</p>
          </div>
          {editable(person, session.userId) &&
            <button className="secondary" aria-label={'Edit access for '+person.displayName}
              onClick={() => {notify(''); select(person.id)}}><Pencil/>Edit access</button>}
        </li>)}
      </ul>
      {controls}
    </>}
  </>
}

function EditMember({original, path, finish}: {
  original: Resource<Membership>; path: string; finish: (saved: boolean) => void
}) {
  const {session,offline} = useAccount()
  const save = useWrite<Membership>(path)
  const [base,setBase] = useState(original)
  const [grant,setGrant] = useState(grantOf(base.value))
  const [changed,setChanged] = useState<Resource<Membership>>()
  const dirty = grant !== grantOf(base.value)
  useDraft(dirty)
  async function update(revoke: boolean) {
    if (!base.tag || changed || (revoke && !window.confirm('Revoke project access for '+base.value.displayName+'?'))) return
    const roles = revoke ? [] : grant === 'member' ? ['member'] : ['member', grant]
    const result = await save.send({roles, state: revoke ? 'revoked' : 'active'}, base.tag, setChanged)
    if (result) finish(true)
  }
  return <section className="panel editor stack">
    <h2>{base.value.displayName}</h2>
    {editable(base.value, session.userId) ? <>
      <div className="field">
        <label htmlFor="role">Project access</label>
        <select id="role" value={grant} disabled={save.busy} onChange={e => setGrant(e.target.value as Grant)}>
          <option value="member">Member</option>
          <option value="author">Member and author</option>
          <option value="independent_reviewer">Member and independent reviewer</option>
          <option value="integrator">Member and integrator</option>
          <option value="operator">Member and operator</option>
          <option value="tester">Member and tester</option>
        </select>
      </div>
      <p>{grant === 'independent_reviewer'
        ? 'Reviewers confirm rules and approve requirements they never wrote. They cannot edit requirement text.'
        : grant === 'integrator' ? 'Integrators bind signed local checkout builds.'
        : grant === 'operator' ? 'Operators can run compatible checks on local fixtures.'
        : grant === 'tester' ? 'Testers assign and record manual runs of approved cases. They cannot test a case they wrote or reviewed.'
        : 'The author role grants no review or administration rights.'}</p>
      {changed ? <div role="alert" className="conflict stack">
        <strong>Access changed while you were editing</strong>
        <p>Current access is {changed.value.state === 'revoked' ? 'revoked' : changed.value.roles.map(label).join(', ')}.</p>
        <button className="secondary" onClick={() => {
          setBase(changed); setGrant(grantOf(changed.value)); setChanged(undefined); save.clear()
        }}>Load current access</button>
      </div> : save.error && <Notice>{save.error.message}</Notice>}
      <div className="form-actions">
        <button className="ghost danger" disabled={save.busy || !!changed || offline || !base.tag} onClick={() => update(true)}>
          <UserRoundMinus/>Revoke access
        </button>
        <div className="actions">
          <button className="secondary" disabled={save.busy} onClick={() => finish(false)}>Cancel</button>
          <button className="primary" disabled={!dirty || save.busy || !!changed || !base.tag || offline} onClick={() => update(false)}>
            {save.busy ? 'Updating…' : 'Save access'}
          </button>
        </div>
      </div>
    </> : <><Notice>This membership cannot be edited.</Notice><button className="secondary" onClick={() => finish(false)}>Back to members</button></>}
  </section>
}
