// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type ReportPreview } from './api'

const project = { id: '44444444-4444-4444-8444-444444444444', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member'], version: 1 }
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
const report: ReportPreview = {
  id: 'r1', code: 'RPT-1', template: 'test_summary', title: 'Test summary', contentHash: 'a'.repeat(64),
  createdAt: '2026-12-22T10:00:00Z', createdBy: { membershipId: 'm', displayName: 'Riley' },
  baseline: { id: 'b1', sequence: 1, current: false }, freshness: 'baseline_superseded', canSaveLocal: false, score: null,
  sections: [
    { key: 'planned', title: 'Planned cases', state: 'stale', reason: 'baseline_superseded', figures: { cases: 1 },
      sourceTime: null, link: 'trace', columns: ['Case', 'Title', 'Revision', 'State'],
      rows: [{ cells: ['TC-1', 'Refund within limit', '1', 'approved'], link: 'cases/c1' }] },
    { key: 'executed', title: 'Executed runs', state: 'unavailable', reason: 'no_completed_run', figures: { runs: 1, open: 1 },
      sourceTime: null, link: 'runs', columns: ['Run', 'State', 'Outcome', 'Cases', 'Finished'],
      rows: [{ cells: ['RUN-1', 'assigned', '', '1', ''], link: 'runs/u1' }] },
  ],
  distribution: { status: 'disabled', reason: 'distribution_policy_required', decision: 'D7' },
}
const trace = { baseline: { id: 'b2', sequence: 2, current: true, createdAt: '2026-12-22T10:00:00Z' },
  baselines: [{ id: 'b2', sequence: 2, current: true, createdAt: '2026-12-22T10:00:00Z' },
    { id: 'b1', sequence: 1, current: false, createdAt: '2026-12-21T10:00:00Z' }] }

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

function serve(created: unknown[]) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json({ displayName: 'Riley', userId: 'r', expiresAt: '2099-01-01T00:00:00Z',
      canCreateProject: false, governancePolicyIds: [] })
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'c' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json(project)
    if (url.startsWith(P + '/report-previews?')) return Response.json({ items: [], nextCursor: null })
    if (url.startsWith(P + '/trace')) return Response.json(trace)
    if (url === P + '/report-previews' && init?.method === 'POST') {
      created.push(JSON.parse(String(init.body)))
      return Response.json(report, { status: 201, headers: { ETag: '"t"' } })
    }
    if (url === P + '/report-previews/r1') return Response.json(report, { headers: { ETag: '"t"' } })
    throw new Error('Unexpected request ' + url)
  })
}

test('a preview binds a chosen baseline and shows the frozen snapshot without a score or export', async () => {
  const created: unknown[] = []
  serve(created)
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/reports'] })
  render(<RouterProvider router={router}/>)
  await screen.findByText('No previews')
  fireEvent.change(await screen.findByLabelText('Baseline'), { target: { value: 'b1' } })
  fireEvent.click(screen.getByRole('button', { name: 'Freeze preview' }))
  await screen.findByRole('heading', { name: 'RPT-1 · Test summary' })
  expect(created).toEqual([{ template: 'test_summary', baselineId: 'b1' }])
  screen.getByText('A newer baseline has replaced the one this preview describes.')
  const executed = screen.getByRole('table', { name: 'Executed runs' })
  within(executed).getByRole('link', { name: 'RUN-1' })
  screen.getByText(/No finished run on this baseline, so nothing counts as executed./)
  expect(within(screen.getByRole('table', { name: 'Planned cases' })).getByRole('link', { name: 'TC-1' })
    .getAttribute('href')).toBe('/projects/' + project.id + '/cases/c1')
  screen.getByText(/No score is shown. Export and publication are disabled/)
  expect(screen.queryByRole('button', { name: /export|publish|download|share/i })).toBeNull()
})
