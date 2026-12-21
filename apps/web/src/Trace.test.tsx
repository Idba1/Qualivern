// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type Trace } from './api'

const session = {
  displayName: 'Riley Reader', userId: 'reader', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '11111111-1111-4111-8111-111111111111', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()

const current = { id: 'b2', sequence: 2, current: true, createdAt: '2026-12-21T10:00:00Z' }
const old = { id: 'b1', sequence: 1, current: false, createdAt: '2026-12-20T10:00:00Z' }
const trace: Trace = {
  baseline: current, baselines: [current, old],
  totals: { requirements: 1, clauses: 2, uncovered: 1, cases: 2, unresolved: 0, approved: 1, blocked: 0, stale: 0, pending: 1 },
  export: { status: 'disabled', reason: 'distribution_policy_required' },
  requirements: [{
    requirementId: 'r1', code: 'REQ-1', title: 'Pay for an order', versionId: 'v1', revision: 1, unresolved: [],
    clauses: [
      { id: 'c1', ordinal: 1, source: 'body', text: 'As a shopper, I want to pay.', rule: null, covered: false, cases: [] },
      { id: 'c2', ordinal: 2, source: 'body', text: 'Confirm payment within 2 seconds.', rule: 'confirmed', covered: true,
        cases: [{ caseId: 'k1', caseCode: 'TC-1', state: 'approved', steps: [1] },
                { caseId: 'k2', caseCode: 'TC-2', state: 'pending', steps: [1, 2] }] },
    ],
    cases: [
      { id: 'k1', code: 'TC-1', title: 'Valid partition', category: 'functional', revision: 1, sourceRevision: 1,
        state: 'approved', reason: 'independent_approval', validation: { id: 'x1', outcome: 'clear', current: true },
        run: { id: 'r1', code: 'RUN-1', state: 'completed', outcome: 'failed',
          defects: [{ id: 'd1', code: 'BUG-1', state: 'confirmed' }] } },
      { id: 'k2', code: 'TC-2', title: 'Boundary', category: 'boundary', revision: 1, sourceRevision: 1,
        state: 'pending', reason: 'validated_held', validation: { id: 'x2', outcome: 'held', current: true }, run: null },
    ],
  }],
}

function mount(handle: (url: string) => Response | undefined) {
  fetchMock.mockImplementation(async input => {
    const url = String(input)
    const json = (data: unknown) => Response.json(data, { headers: { ETag: '"t1"' } })
    if (url === '/api/v1/auth/session') return json(session)
    if (url === '/api/v1/auth/csrf') return json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return json(defaults)
    if (url === P) return json(project)
    const handled = handle(url)
    if (handled) return handled
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/trace'] })
  render(<RouterProvider router={router}/>)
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

test('a member sees clause links, distinct totals and a disabled export', async () => {
  mount(url => url === P + '/trace' ? Response.json(trace) : undefined)
  const totals = await screen.findByLabelText('Trace totals')
  expect(within(totals).getByText('Uncovered clauses').nextSibling?.textContent).toBe('1')
  expect(within(totals).getByText('Approved').nextSibling?.textContent).toBe('1')
  screen.getByText('Uncovered')
  screen.getByText(/An expected result is held for a person/)
  expect(screen.getAllByRole('link', { name: 'TC-2' })[0]?.getAttribute('href')).toBe('/projects/' + project.id + '/cases/k2')
  expect((screen.getByRole('button', { name: 'Export' }) as HTMLButtonElement).disabled).toBe(true)
  expect(screen.getByRole('link', { name: 'RUN-1' }).getAttribute('href')).toBe('/projects/' + project.id + '/runs/r1')
  expect(screen.getByRole('link', { name: 'BUG-1' }).getAttribute('href')).toBe('/projects/' + project.id + '/defects/d1')
  expect(screen.getByText(/RUN-1/).parentElement?.textContent).toContain('failed')
  screen.getByText(/Export is disabled until the data owner approves/)
})

test('a superseded baseline is labelled as history and filters reach the API', async () => {
  const user = userEvent.setup()
  const requested: string[] = []
  mount(url => {
    if (!url.startsWith(P + '/trace')) return undefined
    requested.push(url)
    if (url.includes('baselineId=b1')) return Response.json({ ...trace, baseline: old, requirements: [],
      totals: { ...trace.totals, requirements: 0, clauses: 0, uncovered: 0, cases: 0, approved: 0, pending: 0 } })
    return Response.json(trace)
  })
  await screen.findByText('Confirm payment within 2 seconds.')
  await user.selectOptions(screen.getByLabelText('Show'), 'stale')
  await user.selectOptions(screen.getByLabelText('Baseline'), 'b1')
  await screen.findByText(/Baseline 1 is superseded/)
  screen.getByText('No requirement matches this filter.')
  expect(requested).toContain(P + '/trace?state=stale')
  expect(requested).toContain(P + '/trace?baselineId=b1&state=stale')
})
