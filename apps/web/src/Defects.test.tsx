// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type Defect, type Run } from './api'

const session = {
  displayName: 'Taylor Tester', userId: 'taylor', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '22222222-2222-4222-8222-222222222222', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member', 'tester'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
const person = { membershipId: 'm1', displayName: 'Taylor Tester' }
const defect: Defect = {
  id: 'd1', code: 'BUG-1', state: 'draft', summary: 'TC-1 step 1 failed', reproduction: '1. Pay (seconds = 2)',
  expected: 'Payment is confirmed', actual: 'No confirmation', severity: null, priority: null, author: person,
  confirmedBy: null, confirmedAt: null, withdrawnBy: null, withdrawnAt: null, createdAt: '2026-12-22T10:00:00Z',
  source: { runId: 'run1', runCode: 'RUN-1', runCaseId: 'rc1', caseId: 'k1', caseCode: 'TC-1', caseVersionId: 'cv1',
    revision: 1, stepId: 's1', step: 1, stepResultId: 'a1', attempt: 1, status: 'failed', actual: 'No confirmation',
    recordedAt: '2026-12-22T09:00:00Z' },
  missing: ['severity', 'priority'], blockers: [],
  viewer: { canEdit: true, canConfirm: false, canWithdraw: true }, suggestions: 'disabled', evidence: 'disabled',
}
const failedRun: Run = {
  id: 'run1', code: 'RUN-1', channel: 'manual', state: 'in_progress', outcome: null,
  baseline: { id: 'b1', sequence: 1, current: true }, requestedBy: person, assignee: person,
  createdAt: '2026-12-22T09:00:00Z', finishedAt: null,
  totals: { steps: 1, passed: 0, failed: 1, blocked: 0, skipped: 0, unrecorded: 0 }, summary: null,
  viewer: { canRecord: true, canReassign: false, canReport: true },
  cases: [{ runCaseId: 'rc1', caseId: 'k1', caseCode: 'TC-1', caseVersionId: 'cv1', revision: 1, title: 'Pay',
    preconditions: null, approved: true, steps: [{ stepId: 's1', ordinal: 1, action: 'Pay', testData: [],
      expected: 'Payment is confirmed', defect: null,
      attempts: [{ id: 'a1', attempt: 1, status: 'failed', expected: 'Payment is confirmed', actual: 'No confirmation',
        reason: null, recordedBy: 'Taylor Tester', createdAt: '2026-12-22T09:00:00Z' }],
      result: { id: 'a1', attempt: 1, status: 'failed', expected: 'Payment is confirmed', actual: 'No confirmation',
        reason: null, recordedBy: 'Taylor Tester', createdAt: '2026-12-22T09:00:00Z' } }] }],
  evidence: 'disabled', scope: null,
}

type Sent = { url: string; method: string; body: unknown; headers: Headers }
function mount(path: string, handle: (url: string, method: string) => Response | undefined) {
  const sent: Sent[] = []
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    if (url === '/api/v1/auth/session') return Response.json(session)
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json(project)
    if (method !== 'GET') sent.push({ url, method, body: JSON.parse(String(init?.body)), headers: new Headers(init?.headers) })
    const handled = handle(url, method)
    if (handled) return handled
    throw new Error('Unexpected request ' + method + ' ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })
  render(<RouterProvider router={router}/>)
  return { sent, router }
}
const tagged = (data: unknown, tag: string, status = 200) => Response.json(data, { status, headers: { ETag: tag } })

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

test('the assignee reports a failed step and lands on the draft', async () => {
  const user = userEvent.setup()
  const { sent, router } = mount('/projects/' + project.id + '/runs/run1', url => {
    if (url === P + '/runs/run1') return tagged(failedRun, '"r1"')
    if (url === P + '/defects') return tagged(defect, '"d1"', 201)
    if (url === P + '/defects/d1') return tagged(defect, '"d1"')
  })
  await user.click(await screen.findByRole('button', { name: 'Report defect' }))
  expect(sent[0]?.body).toEqual({ stepResultId: 'a1' })
  expect(sent[0]?.headers.get('idempotency-key')).toBeTruthy()
  await screen.findByRole('heading', { name: 'BUG-1' })
  expect(router.state.location.pathname).toBe('/projects/' + project.id + '/defects/d1')
})

test('the author sets severity and priority, saves, then confirms', async () => {
  const user = userEvent.setup()
  const ready = { ...defect, severity: 'major' as const, priority: 'high' as const, missing: [],
    viewer: { ...defect.viewer, canConfirm: true } }
  const confirmed = { ...ready, state: 'confirmed' as const, confirmedBy: person, confirmedAt: '2026-12-22T11:00:00Z',
    viewer: { canEdit: false, canConfirm: false, canWithdraw: false } }
  const { sent } = mount('/projects/' + project.id + '/defects/d1', (url, method) => {
    if (url === P + '/defects/d1' && method === 'GET') return tagged(defect, '"d1"')
    if (url === P + '/defects/d1' && method === 'PUT') return tagged(ready, '"d2"')
    if (url === P + '/defects/d1/confirmations') return tagged(confirmed, '"d3"')
  })
  const confirm = await screen.findByRole('button', { name: 'Confirm defect' }) as HTMLButtonElement
  expect(confirm.disabled).toBe(true)
  screen.getByText('Set severity and priority to confirm.')
  screen.getByText(/Suggested wording is disabled/)
  await user.selectOptions(screen.getByLabelText('Severity'), 'major')
  await user.selectOptions(screen.getByLabelText('Priority'), 'high')
  expect(confirm.disabled).toBe(true)
  await user.click(screen.getByRole('button', { name: 'Save draft' }))
  expect(sent[0]?.method).toBe('PUT')
  expect(sent[0]?.headers.get('if-match')).toBe('"d1"')
  expect(sent[0]?.body).toMatchObject({ severity: 'major', priority: 'high', actual: 'No confirmation' })
  await user.click(await screen.findByRole('button', { name: 'Confirm defect' }))
  expect(sent[1]?.url).toBe(P + '/defects/d1/confirmations')
  expect(sent[1]?.headers.get('if-match')).toBe('"d2"')
  await screen.findByText('Confirmed by')
  expect(screen.queryByRole('button', { name: 'Confirm defect' })).toBeNull()
})

test('a changed source explains why confirmation is blocked', async () => {
  const blocked = { ...defect, severity: 'minor' as const, priority: 'low' as const, missing: [],
    blockers: ['source_changed' as const] }
  mount('/projects/' + project.id + '/defects/d1', url => {
    if (url === P + '/defects/d1') return tagged(blocked, '"d1"')
  })
  await screen.findByText(/A later attempt replaced this failure/)
  expect((screen.getByRole('button', { name: 'Confirm defect' }) as HTMLButtonElement).disabled).toBe(true)
})

test('the list filters by state and links each report', async () => {
  const user = userEvent.setup()
  const requested: string[] = []
  mount('/projects/' + project.id + '/defects', url => {
    if (url.startsWith(P + '/defects?')) {
      requested.push(url)
      return Response.json({ items: [{ id: 'd1', code: 'BUG-1', state: 'confirmed', summary: 'No confirmation',
        severity: 'major', priority: 'high', caseCode: 'TC-1', step: 1, runId: 'run1', createdAt: defect.createdAt }],
        nextCursor: null, total: 1 })
    }
  })
  const link = await screen.findByRole('link', { name: 'BUG-1' })
  expect(link.getAttribute('href')).toBe('/projects/' + project.id + '/defects/d1')
  await user.selectOptions(screen.getByLabelText('Filter defects by state'), 'confirmed')
  await screen.findByRole('link', { name: 'BUG-1' })
  expect(requested.at(-1)).toContain('state=confirmed')
})
