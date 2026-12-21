// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type LibraryItem, type Run } from './api'

const session = {
  displayName: 'Taylor Tester', userId: 'taylor', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '11111111-1111-4111-8111-111111111111', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member', 'tester'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
const item: LibraryItem = {
  caseId: 'k1', caseCode: 'TC-1', requirementCode: 'REQ-1', caseVersionId: 'cv1', revision: 1,
  title: 'Confirm payment', category: 'functional', priority: null, openRuns: 0,
}
const totals = { steps: 2, passed: 0, failed: 0, blocked: 0, skipped: 0, unrecorded: 2 }
const step = (id: string, ordinal: number) => ({ stepId: id, ordinal, action: 'Pay', testData: [{ name: 'seconds', value: '2' }],
  expected: 'Payment is confirmed', attempts: [], result: null, defect: null })
const run: Run = {
  id: 'run1', code: 'RUN-1', channel: 'manual', state: 'assigned', outcome: null,
  baseline: { id: 'b1', sequence: 1, current: true },
  requestedBy: { membershipId: 'm1', displayName: 'Taylor Tester' }, assignee: { membershipId: 'm1', displayName: 'Taylor Tester' },
  createdAt: '2026-12-22T10:00:00Z', finishedAt: null, totals, summary: null,
  viewer: { canRecord: true, canReassign: true, canReport: true },
  cases: [{ runCaseId: 'rc1', caseId: 'k1', caseCode: 'TC-1', caseVersionId: 'cv1', revision: 1, title: 'Confirm payment',
    preconditions: null, approved: true, steps: [step('s1', 1), step('s2', 2)] }],
  evidence: 'disabled', scope: null,
}

type Sent = { url: string; method: string; body: unknown; headers: Headers }
function mount(path: string, handle: (url: string, init?: RequestInit) => Response | undefined) {
  const sent: Sent[] = []
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const json = (data: unknown) => Response.json(data, { headers: { ETag: '"t1"' } })
    if (url === '/api/v1/auth/session') return json(session)
    if (url === '/api/v1/auth/csrf') return json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return json(defaults)
    if (url === P) return json(project)
    if (init?.method && init.method !== 'GET')
      sent.push({ url, method: init.method, body: JSON.parse(String(init.body)), headers: new Headers(init.headers) })
    const handled = handle(url, init)
    if (handled) return handled
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })
  render(<RouterProvider router={router}/>)
  return { sent, router }
}
const etag = (data: unknown, status = 200) => Response.json(data, { status, headers: { ETag: '"t2"' } })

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

test('a tester assigns approved revisions to an eligible tester', async () => {
  const user = userEvent.setup()
  const { sent, router } = mount('/projects/' + project.id + '/runs', url => {
    if (url.startsWith(P + '/manual-library')) return Response.json({ items: [item], nextCursor: null, total: 1 })
    if (url === P + '/testers') return Response.json({ items: [{ membershipId: 'm1', displayName: 'Taylor Tester' },
      { membershipId: 'm2', displayName: 'Casey' }] })
    if (url.startsWith(P + '/runs?')) return Response.json({ items: [], nextCursor: null })
    if (url === P + '/manual-runs') return etag(run, 201)
    if (url === P + '/runs/run1') return etag(run)
  })
  const library = await screen.findByRole('list', { name: 'Approved case revisions' })
  const assign = screen.getByRole('button', { name: /Assign run/ }) as HTMLButtonElement
  expect(assign.disabled).toBe(true)
  await user.click(within(library).getByRole('checkbox'))
  await user.selectOptions(screen.getByLabelText('Tester'), 'm2')
  await user.click(assign)
  expect(sent[0]?.url).toBe(P + '/manual-runs')
  expect(sent[0]?.body).toEqual({ assigneeId: 'm2', caseVersionIds: ['cv1'] })
  expect(sent[0]?.headers.get('idempotency-key')).toBeTruthy()
  await screen.findByRole('heading', { name: 'RUN-1' })
  expect(router.state.location.pathname).toBe('/projects/' + project.id + '/runs/run1')
})

test('an involved tester is refused with a clear reason', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/runs', url => {
    if (url.startsWith(P + '/manual-library')) return Response.json({ items: [item], nextCursor: null, total: 1 })
    if (url === P + '/testers') return Response.json({ items: [{ membershipId: 'm2', displayName: 'Jamie' }] })
    if (url.startsWith(P + '/runs?')) return Response.json({ items: [], nextCursor: null })
    if (url === P + '/manual-runs') return Response.json({ type: 'about:blank', title: 'Forbidden', status: 403,
      code: 'tester_not_independent', correlationId: crypto.randomUUID() }, { status: 403 })
  })
  await user.click(within(await screen.findByRole('list', { name: 'Approved case revisions' })).getByRole('checkbox'))
  await user.selectOptions(screen.getByLabelText('Tester'), 'm2')
  await user.click(screen.getByRole('button', { name: /Assign run/ }))
  await screen.findByText(/wrote, reviewed or approved one of the chosen cases/)
})

test('members without the tester role see runs but cannot assign', async () => {
  const reader = { ...project, roles: ['member'] }
  fetchMock.mockImplementation(async input => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json(session)
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'challenge' })
    if (url === P) return Response.json(reader)
    if (url.startsWith(P + '/runs?')) return Response.json({ items: [{ id: 'run1', code: 'RUN-1', state: 'completed',
      outcome: 'incomplete', assignee: run.assignee, caseCount: 1, baselineId: 'b1', createdAt: run.createdAt,
      finishedAt: run.createdAt }], nextCursor: null })
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/runs'] })
  render(<RouterProvider router={router}/>)
  const runs = await screen.findByRole('list', { name: 'Manual runs' })
  within(runs).getByText('Incomplete')
  screen.getByText(/Only members with the tester role/)
  expect(screen.queryByRole('button', { name: /Assign run/ })).toBeNull()
})

test('the assignee records results, corrections need text and blocked steps leave the run incomplete', async () => {
  const user = userEvent.setup()
  const recorded = { ...run, state: 'in_progress' as const, viewer: { canRecord: true, canReassign: false, canReport: true },
    totals: { ...totals, blocked: 1, unrecorded: 1 },
    cases: [{ ...run.cases[0]!, steps: [{ ...step('s1', 1), result: { id: 'a1', attempt: 1, status: 'blocked' as const,
      expected: 'Payment is confirmed', actual: null, reason: 'Sandbox down', recordedBy: 'Taylor Tester',
      createdAt: run.createdAt } }, step('s2', 2)] }] }
  const finished = { ...recorded, state: 'completed' as const, outcome: 'incomplete' as const, viewer: { canRecord: false, canReassign: false, canReport: true },
    finishedAt: run.createdAt, summary: { totals: recorded.totals, unresolved: [
      { caseCode: 'TC-1', runCaseId: 'rc1', stepId: 's1', step: 1, status: 'blocked' as const },
      { caseCode: 'TC-1', runCaseId: 'rc1', stepId: 's2', step: 2, status: 'unrecorded' as const }] } }
  const { sent } = mount('/projects/' + project.id + '/runs/run1', url => {
    if (url === P + '/runs/run1') return etag(run)
    if (url === P + '/testers') return Response.json({ items: [{ membershipId: 'm1', displayName: 'Taylor Tester' }] })
    if (url === P + '/runs/run1/step-results') return etag(recorded, 201)
    if (url === P + '/runs/run1/completions') return etag(finished)
  })
  await screen.findByRole('heading', { name: 'RUN-1' })
  screen.getByText(/Evidence files are disabled/)
  const first = screen.getByRole('group', { name: 'Record step 1' })
  await user.selectOptions(within(first).getByLabelText('Result'), 'blocked')
  const save = within(first).getByRole('button', { name: 'Save result' }) as HTMLButtonElement
  expect(save.disabled).toBe(true)
  await user.type(within(first).getByLabelText('Reason'), 'Sandbox down')
  await user.click(save)
  expect(sent[0]?.body).toEqual({ runCaseId: 'rc1', stepId: 's1', status: 'blocked', actual: null, reason: 'Sandbox down' })
  await screen.findByRole('group', { name: 'Correct step 1' })
  screen.getByText(/never passed/)
  expect(screen.queryByRole('heading', { name: 'Reassign' })).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Finish run' }))
  expect(sent[1]?.url).toBe(P + '/runs/run1/completions')
  expect(sent[1]?.headers.get('if-match')).toBe('"t2"')
  await screen.findByRole('heading', { name: 'Unresolved steps' })
  screen.getByText('TC-1 step 2: Unrecorded')
  expect(screen.queryByRole('button', { name: 'Finish run' })).toBeNull()
})
