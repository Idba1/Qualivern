// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type Readiness } from './api'

const project = { id: '44444444-4444-4444-8444-444444444444', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member'], version: 1 }
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
const data: Readiness = {
  baseline: { id: 'b2', sequence: 2, current: true, createdAt: '2026-12-22T10:00:00Z' },
  baselines: [{ id: 'b2', sequence: 2, current: true, createdAt: '2026-12-22T10:00:00Z' }],
  policy: { id: null, state: 'not_approved', decision: 'D5' }, score: null,
  decision: { state: 'withheld', reason: 'release_policy_required' },
  gates: [
    { key: 'traceability', label: 'Requirement coverage (M06)', state: 'available', reason: 'derived',
      figures: { uncovered: 1 }, sourceTime: '2026-12-22T10:00:00Z', link: 'trace', decisions: [] },
    { key: 'api_testing', label: 'API testing (M11)', state: 'unavailable', reason: 'no_completed_run', figures: {},
      sourceTime: null, link: 'execution', decisions: [] },
  ],
  blockers: [{ kind: 'confirmed_defects', count: 2, link: 'defects' }],
  viewer: { canDecide: false, canOverride: false },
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

test('readiness lists gates without passing any and offers no decision', async () => {
  fetchMock.mockImplementation(async input => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json({ displayName: 'Riley', userId: 'r', expiresAt: '2099-01-01T00:00:00Z',
      canCreateProject: false, governancePolicyIds: [] })
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'c' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json(project)
    if (url === P + '/readiness') return Response.json(data)
    throw new Error('Unexpected request ' + url)
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/readiness'] })
  render(<RouterProvider router={router}/>)
  const gates = await screen.findByRole('list', { name: 'Gates' })
  within(gates).getByText('Evidence available')
  within(gates).getByText(/Baseline created/)
  within(gates).getByText(/No finished run on this baseline./)
  expect(within(gates).getByRole('link', { name: 'API testing (M11)' }).getAttribute('href')).toBe('/projects/' + project.id + '/execution')
  expect(within(gates).queryByText(/Passed/)).toBeNull()
  screen.getByText('Release policy not approved. Score and decision are withheld.')
  expect(screen.getByRole('link', { name: 'Confirmed defects' }).getAttribute('href')).toBe('/projects/' + project.id + '/defects')
  expect(screen.queryByRole('button', { name: /approve|release|override/i })).toBeNull()
})
