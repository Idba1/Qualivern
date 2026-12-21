// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type RegressionCandidates, type RegressionScope } from './api'

const session = {
  displayName: 'Jamie Reviewer', userId: 'jamie', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '33333333-3333-4333-8333-333333333333', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member', 'independent_reviewer'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
const candidates: RegressionCandidates = {
  baseline: { id: 'b2', sequence: 2 }, changedRequirements: 1,
  affected: [{ caseId: 'k2', caseCode: 'TC-2', caseVersionId: 'v2', revision: 2, title: 'Receipt', requirementCode: 'REQ-1',
    changedOutcomes: 0, rank: 1, reasons: ['requirement_changed'] }],
  unaffected: [{ caseId: 'k3', caseCode: 'TC-3', caseVersionId: 'v3', revision: 1, title: 'Partial', requirementCode: 'REQ-2',
    changedOutcomes: 0 }],
  unresolved: [{ caseId: 'k1', caseCode: 'TC-1', requirementCode: 'REQ-1' }],
  viewer: { canSelect: true },
}
const observation = (outcome: 'passed' | 'failed', code: string) => ({ runId: code, runCode: code, caseVersionId: 'v2', outcome })
const scope: RegressionScope = {
  id: 's1', code: 'REG-1', rationale: 'Refund cap raised', scopeHash: 'h', baseline: { id: 'b2', sequence: 2, current: true },
  reviewer: { membershipId: 'm1', displayName: 'Jamie Reviewer' }, createdAt: '2026-12-22T10:00:00Z',
  items: [{ caseId: 'k2', caseCode: 'TC-2', caseVersionId: 'v2', revision: 2, title: 'Receipt', decision: 'included',
    basis: 'impact', rank: 1, reason: null }],
  runs: [{ id: 'run2', code: 'RUN-2', state: 'completed', outcome: 'failed' }],
  comparison: { items: [{ caseId: 'k2', previous: observation('passed', 'RUN-1'), current: observation('failed', 'RUN-2'), change: 'regressed' }],
    totals: { included: 1, observed: 1, passed: 0, failed: 1, incomplete: 0, unobserved: 0, regressed: 1, fixed: 0, new: 0 } },
  viewer: { canRun: false },
}

type Sent = { url: string; body: unknown }
function mount(path: string, roles: string[], handle: (url: string) => Response | undefined) {
  const sent: Sent[] = []
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json(session)
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json({ ...project, roles })
    if (init?.method && init.method !== 'GET') sent.push({ url, body: JSON.parse(String(init.body)) })
    const handled = handle(url)
    if (handled) return handled
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })
  render(<RouterProvider router={router}/>)
  return { sent, router }
}
const tagged = (data: unknown, status = 200) => Response.json(data, { status, headers: { ETag: '"s1"' } })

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

test('a reviewer includes affected cases, adds others only with a reason and freezes the scope', async () => {
  const user = userEvent.setup()
  const { sent, router } = mount('/projects/' + project.id + '/regression', project.roles, url => {
    if (url === P + '/regression-candidates') return tagged(candidates)
    if (url.startsWith(P + '/regression-scopes?')) return Response.json({ items: [], nextCursor: null })
    if (url === P + '/regression-scopes') return tagged(scope, 201)
    if (url === P + '/regression-scopes/s1') return tagged(scope)
  })
  await screen.findByText(/cannot run: TC-1/)
  const freeze = screen.getByRole('button', { name: /Freeze scope/ }) as HTMLButtonElement
  expect(freeze.textContent).toContain('(1)')
  await user.selectOptions(screen.getByLabelText('Decision for TC-3'), 'included')
  await user.type(screen.getByLabelText('Rationale'), 'Refund cap raised')
  expect(freeze.disabled).toBe(true)
  await user.type(screen.getByLabelText('Reason for TC-3'), 'Shares the receipt')
  expect(freeze.disabled).toBe(false)
  await user.click(freeze)
  expect(sent[0]?.body).toEqual({ rationale: 'Refund cap raised', excluded: [], included: [
    { caseVersionId: 'v2', reason: null }, { caseVersionId: 'v3', reason: 'Shares the receipt' }] })
  await screen.findByRole('heading', { name: 'REG-1' })
  expect(router.state.location.pathname).toBe('/projects/' + project.id + '/regression/s1')
})

test('excluding an affected case needs a reason', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/regression', project.roles, url => {
    if (url === P + '/regression-candidates') return tagged(candidates)
    if (url.startsWith(P + '/regression-scopes?')) return Response.json({ items: [], nextCursor: null })
  })
  await user.selectOptions(await screen.findByLabelText('Decision for TC-2'), 'excluded')
  await user.type(screen.getByLabelText('Rationale'), 'x')
  const freeze = screen.getByRole('button', { name: /Freeze scope/ }) as HTMLButtonElement
  expect(freeze.disabled).toBe(true)
})

test('members see the comparison and testers run exactly the scope', async () => {
  const user = userEvent.setup()
  const { sent } = mount('/projects/' + project.id + '/regression/s1', ['member', 'tester'], url => {
    if (url === P + '/regression-scopes/s1') return tagged({ ...scope, viewer: { canRun: true } })
    if (url === P + '/testers') return Response.json({ items: [{ membershipId: 't1', displayName: 'Taylor' }] })
    if (url === P + '/manual-runs') return tagged({ id: 'run3' }, 201)
    if (url === P + '/runs/run3') return new Response(null, { status: 404 })
  })
  const cases = await screen.findByRole('list', { name: 'Scope cases' })
  within(cases).getByText('Regressed')
  expect(within(cases).getByText(/before: passed in RUN-1/)).toBeTruthy()
  expect(within(screen.getByLabelText('Comparison totals')).getByText('Regressed').nextSibling?.textContent).toBe('1')
  await screen.findByRole('option', { name: 'Taylor' })
  await user.selectOptions(screen.getByLabelText('Tester'), 't1')
  await user.click(screen.getByRole('button', { name: 'Create regression run' }))
  expect(sent[0]).toEqual({ url: P + '/manual-runs', body: { assigneeId: 't1', caseVersionIds: ['v2'], scopeId: 's1' } })
})

test('other members see ranked candidates read-only', async () => {
  mount('/projects/' + project.id + '/regression', ['member'], url => {
    if (url === P + '/regression-candidates') return tagged({ ...candidates, viewer: { canSelect: false } })
    if (url.startsWith(P + '/regression-scopes?')) return Response.json({ items: [], nextCursor: null })
  })
  await screen.findByText(/Only an independent reviewer/)
  expect(screen.queryByRole('button', { name: /Freeze scope/ })).toBeNull()
})
