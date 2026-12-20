// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type Analysis, type FrozenClause, type Question, type Requirement, type Revision } from './api'

const session = {
  displayName: 'Avery Author', userId: 'author', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '11111111-1111-4111-8111-111111111111', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member', 'author'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const head: Revision = {
  id: 'v1', revision: 1, previousId: null, title: 'Fast payment', kind: 'requirement', priority: 'high',
  state: 'draft', contentHash: 'a'.repeat(64), createdAt: '2026-12-20T10:00:00Z', submittedAt: null,
  body: 'The page must load fast.', sourceRef: null, criteria: [], frozenClauses: [], decision: null,
}
const question: Question = {
  id: 'q1', ordinal: 1, clause: 1, kind: 'vague_term', term: 'fast', required: true, status: 'open',
  prompt: '"fast" has no measurable meaning. Define it with a value and unit.', response: null, sourceRef: null,
}
const requirement = (patch: Partial<Requirement> = {}): Requirement => ({
  id: 'r1', code: 'REQ-1', projectId: project.id, reviewState: 'draft', approvedRevision: null,
  generationEligible: false, viewer: { author: true, reviewer: false, independent: false }, head: { ...head }, analysis: null,
  revisions: [{ ...head }], ...patch,
})
const analysis: Omit<Analysis, 'questions'> = {
  id: 'a1', versionId: 'v1', createdAt: '2026-12-20T10:01:00Z', method: 'rules-v1', actors: [], conditions: [],
  inputs: [], expectedBehavior: ['load fast'], insufficientSource: false, clarifications: [],
  clauses: [{ ordinal: 1, source: 'body', start: 0, end: 24, text: head.body, mode: 'informal', proposal: null }],
}
const fetchMock = vi.fn<typeof fetch>()

function mount(path: string, handle: (url: string, init?: RequestInit) => Response | undefined) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const json = (data: unknown, status = 200) => Response.json(data, { status, headers: { ETag: '"t1"' } })
    if (url === '/api/v1/auth/session') return json(session)
    if (url === '/api/v1/auth/csrf') return json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return json(defaults)
    if (url === P) return json(project)
    const handled = handle(url, init)
    if (handled) return handled
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })
  render(<RouterProvider router={router}/>)
  return router
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  fetchMock.mockReset()
})

test('an empty inventory is distinct from no matches and filters reach the API', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/requirements', url =>
    url.startsWith(P + '/requirements?') ? Response.json({ items: [], nextCursor: null }) : undefined)
  await screen.findByText('No requirements yet')
  await user.selectOptions(screen.getByLabelText('Filter by priority'), 'critical')
  await screen.findByText('No matching requirements')
  expect(fetchMock.mock.calls.map(([url]) => String(url))).toContain(P + '/requirements?sort=-created_at&priority=critical')
})

test('a blank title or text keeps the draft and sends nothing', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/requirements/new', () => undefined)
  await user.click(await screen.findByRole('button', { name: 'Create requirement' }))
  await screen.findByText('Enter a title.')
  screen.getByText('Enter the requirement text.')
  expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
})

test('a required vague-term question blocks submission until the author answers it', async () => {
  const user = userEvent.setup()
  const answered = requirement({
    head: { ...head, id: 'v2', revision: 2, previousId: 'v1' },
    analysis: { ...analysis, questions: [{ ...question, status: 'answered', response: 'Under 2 seconds' }] },
  })
  mount('/projects/' + project.id + '/requirements/r1', (url, init) => {
    if (url === P + '/requirements/r1') return Response.json(requirement(), { headers: { ETag: '"t1"' } })
    if (url === P + '/requirement-versions/v1/analyses')
      return Response.json(requirement({ analysis: { ...analysis, questions: [question] } }), { status: 201, headers: { ETag: '"t1"' } })
    if (url === P + '/requirement-questions/q1/clarifications') {
      expect(JSON.parse(String(init?.body))).toEqual({ action: 'answer', response: 'Under 2 seconds', sourceRef: null })
      expect(new Headers(init?.headers).get('If-Match')).toBe('"t1"')
      return Response.json(answered, { status: 201, headers: { ETag: '"t2"' } })
    }
    return undefined
  })
  await screen.findByText('This revision has not been analyzed.')
  expect(screen.getByRole('button', { name: 'Submit for review' }).hasAttribute('disabled')).toBe(true)
  await user.click(screen.getByRole('button', { name: 'Analyze' }))
  await screen.findByText(question.prompt)
  expect(screen.getByRole('button', { name: 'Submit for review' }).hasAttribute('disabled')).toBe(true)
  await user.click(screen.getByRole('button', { name: 'Answer' }))
  await screen.findByText('Enter a clarification before answering.')
  await user.type(screen.getByLabelText('Clarification'), 'Under 2 seconds')
  await user.click(screen.getByRole('button', { name: 'Answer' }))
  await waitFor(() => expect(screen.getByRole('button', { name: 'Submit for review' }).hasAttribute('disabled')).toBe(false))
  screen.getByText(/No approved revision/)
  screen.getByText(/Revision 2/, { selector: 'p' })
})

const clause: FrozenClause = { id: 'c1', lineageId: 'l1', textHash: 'b'.repeat(64), ordinal: 1, source: 'body', start: 0,
  end: 36, mode: 'formal_candidate', proposal: { comparator: '<=', bound: '2', unit: 'seconds', phrase: 'within 2 seconds' },
  ruleDecision: null }
const timed: Revision = {
  ...head, state: 'submitted', submittedAt: '2026-12-20T10:05:00Z', body: 'The page must load within 2 seconds.',
  frozenClauses: [clause],
}
const reviewer = { author: false, reviewer: true, independent: true }

test('a reviewer confirms the proposed rule before approval and the approved revision is shown', async () => {
  const user = userEvent.setup()
  const submitted = requirement({ reviewState: 'awaiting_review', viewer: reviewer, head: timed })
  const confirmed = requirement({ ...submitted, head: { ...timed, frozenClauses: [{ ...clause, ruleDecision: {
    id: 'd1', decision: 'confirmed', condition: 'Page requested', comparator: '<=', threshold: '2', unit: 'seconds',
    consequence: 'Page is usable', otherwise: 'Show a timeout', reason: null, reviewerName: 'Jamie',
    decidedAt: '2026-12-20T10:06:00Z' } }] } })
  const approved = requirement({ ...confirmed, reviewState: 'approved', approvedRevision: 1, generationEligible: true,
    head: { ...confirmed.head, state: 'approved', decision: { outcome: 'approved', reason: 'Matches the brief',
      reviewerName: 'Jamie', decidedAt: '2026-12-20T10:07:00Z', contentHash: 'a'.repeat(64), replacedRevision: null } } })
  mount('/projects/' + project.id + '/requirements/r1', (url, init) => {
    if (url === P + '/requirements/r1') return Response.json(submitted, { headers: { ETag: '"t1"' } })
    if (url === P + '/requirement-clauses/c1/rule-decisions') {
      expect(JSON.parse(String(init?.body))).toEqual({ decision: 'confirmed', condition: 'Page requested',
        comparator: '<=', threshold: '2', unit: 'seconds', consequence: 'Page is usable', otherwise: 'Show a timeout' })
      return Response.json(confirmed, { status: 201, headers: { ETag: '"t1"' } })
    }
    if (url === P + '/requirement-versions/v1/decisions') {
      expect(JSON.parse(String(init?.body))).toEqual({ outcome: 'approve', reason: 'Matches the brief' })
      expect(new Headers(init?.headers).get('If-Match')).toBe('"t1"')
      return Response.json(approved, { headers: { ETag: '"t2"' } })
    }
    return undefined
  })
  await screen.findByRole('heading', { name: 'Independent review' })
  await user.type(screen.getByLabelText('Decision reason'), 'Matches the brief')
  expect(screen.getByRole('button', { name: 'Approve revision 1' }).hasAttribute('disabled')).toBe(true)
  await user.type(screen.getByLabelText('Condition'), 'Page requested')
  await user.type(screen.getByLabelText('Consequence'), 'Page is usable')
  await user.type(screen.getByLabelText('Otherwise (optional)'), 'Show a timeout')
  await user.click(screen.getByRole('button', { name: 'Confirm rule' }))
  await screen.findByText('Rule confirmed')
  screen.getByText(/Otherwise Show a timeout/)
  await user.click(screen.getByRole('button', { name: 'Approve revision 1' }))
  await screen.findByText(/Revision 1 is approved and pinned/)
  expect(screen.queryByRole('heading', { name: 'Independent review' })).toBeNull()
})

test('a reviewer who worked on the requirement gets no decision controls', async () => {
  mount('/projects/' + project.id + '/requirements/r1', url => url === P + '/requirements/r1'
    ? Response.json(requirement({ reviewState: 'awaiting_review', head: timed,
      viewer: { author: false, reviewer: true, independent: false } }), { headers: { ETag: '"t1"' } }) : undefined)
  await screen.findByText(/so you cannot review it/)
  expect(screen.queryByRole('button', { name: /Approve/ })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Confirm rule' })).toBeNull()
})
