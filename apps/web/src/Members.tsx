import { useState } from 'react'
import { ArrowLeft, Pencil, UserRoundMinus } from 'lucide-react'
import { Link } from 'react-router'
import type { Membership, Resource } from './api'
import { Avatar, label, Notice, PageTitle, useAccount, useList, useDraft, useResource, useWrite } from './ui'

function editable(member: Membership, userId: string) {
  return member.userId !== userId && member.state === 'active' && member.roles.includes('member')
    && member.roles.every(role => role === 'member' || role === 'author')
}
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
  const [author,setAuthor] = useState(base.value.roles.includes('author'))
  const [changed,setChanged] = useState<Resource<Membership>>()
  const dirty = author !== base.value.roles.includes('author')
  useDraft(dirty)
  async function update(revoke: boolean) {
    if (!base.tag || changed || (revoke && !window.confirm('Revoke project access for '+base.value.displayName+'?'))) return
    const roles = revoke ? [] : author ? ['member','author'] : ['member']
    const result = await save.send({roles, state: revoke ? 'revoked' : 'active'}, base.tag, setChanged)
    if (result) finish(true)
  }
  return <section className="panel editor stack">
    <h2>{base.value.displayName}</h2>
    {editable(base.value, session.userId) ? <>
      <div className="field">
        <label htmlFor="role">Project access</label>
        <select id="role" value={author?'author':'member'} disabled={save.busy} onChange={e => setAuthor(e.target.value==='author')}>
          <option value="member">Member</option>
          <option value="author">Member and author</option>
        </select>
      </div>
      <p>Authors can prepare requirements and test cases. This role grants no review rights.</p>
      {changed ? <div role="alert" className="conflict stack">
        <strong>Access changed while you were editing</strong>
        <p>Current access is {changed.value.state === 'revoked' ? 'revoked' : changed.value.roles.map(label).join(', ')}.</p>
        <button className="secondary" onClick={() => {
          setBase(changed); setAuthor(changed.value.roles.includes('author')); setChanged(undefined); save.clear()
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
