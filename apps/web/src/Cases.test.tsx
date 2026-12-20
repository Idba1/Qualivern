// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type FrozenClause, type Generation, type Requirement, type Revision, type TestCase } from './api'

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
const requirement = (patch: Partial<Requirement> = {}): Requirement => ({
  id: 'r1', code: 'REQ-1', projectId: project.id, reviewState: 'draft', approvedRevision: null,
  generationEligible: false, viewer: { author: true, reviewer: false, independent: false }, head: { ...head }, analysis: null,
  revisions: [{ ...head }], ...patch,
})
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

const rule: FrozenClause = { id: 'c1', lineageId: 'l1', textHash: 'b'.repeat(64), ordinal: 1, source: 'body', start: 0,
  end: 36, mode: 'formal_candidate', proposal: null, ruleDecision: { id: 'd1', decision: 'confirmed', condition: 'Page requested',
    comparator: '<=', threshold: '2', unit: 'seconds', consequence: 'Page usable', reason: null, reviewerName: 'Jamie',
    decidedAt: '2026-12-20T10:06:00Z' } }
const approvedHead: Revision = { ...head, state: 'approved', submittedAt: '2026-12-20T10:05:00Z',
  body: 'The page must load within 2 seconds.', frozenClauses: [rule], decision: null }
const approved = requirement({ reviewState: 'approved', approvedRevision: 1, generationEligible: true, head: approvedHead,
  revisions: [approvedHead] })
const summary = { id: 'k1', code: 'TC-1', requirementCode: 'REQ-1', revision: 1, category: 'boundary' as const,
  origin: 'rule_example' as const, title: 'REQ-1 boundary: Page requested <= 2 seconds', priority: null, archived: false,
  updatedAt: '2026-12-20T11:00:00Z' }
const generation: Generation = { id: 'g1', projectId: project.id, requirementId: 'r1', requirementCode: 'REQ-1', versionId: 'v1',
  revision: 1, baselineId: 'b1', route: 'rules_only', method: 'rules-v1', categories: ['boundary', 'edge'], steps: { c1: '1' },
  createdAt: '2026-12-20T11:00:00Z', cases: [summary], coverage: { boundary: 1, edge: 0 },
  skipped: [{ category: 'edge', clauseId: null, reason: 'model_route_required' }] }
const testCase: TestCase = { id: 'k1', code: 'TC-1', projectId: project.id, requirementId: 'r1', requirementCode: 'REQ-1',
  archivedAt: null, reviewState: 'draft', generation: { id: 'g1', route: 'rules_only', method: 'rules-v1', createdAt: '2026-12-20T11:00:00Z' },
  head: { id: 'cv1', revision: 1, previousId: null, origin: 'rule_example', category: 'boundary', title: summary.title, priority: null,
    contentHash: 'c'.repeat(64), sourceRevision: 1, sourceVersionId: 'v1', createdAt: '2026-12-20T11:00:00Z', preconditions: null,
    steps: [{ ordinal: 1, action: 'Enter Page requested', testData: [{ name: 'Page requested', value: '3 seconds' }],
      assertion: { expected: 'Page usable does not happen', input: { value: '3' }, predicate: { holds: false },
        sources: [{ clauseId: 'c1', kind: 'rule', start: 0, end: 36, text: 'The page must load within 2 seconds.' }] } }] },
  revisions: [] }

test('an author generates rule examples from the approved revision and sees skipped categories', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/requirements/r1', (url, init) => {
    if (url === P + '/requirements/r1') return Response.json(approved, { headers: { ETag: '"t1"' } })
    if (url === P + '/requirements/r1/versions/1') return Response.json({ ...approvedHead, analysis: null })
    if (url === P + '/generations') {
      expect(JSON.parse(String(init?.body))).toEqual({ requirementId: 'r1', versionId: 'v1',
        categories: ['boundary', 'edge'], steps: { c1: '1' } })
      return Response.json(generation, { status: 201 })
    }
    return undefined
  })
  await screen.findByRole('heading', { name: 'Generate test cases' })
  await user.click(screen.getByLabelText('Functional'))
  await user.click(screen.getByLabelText('Negative'))
  await user.click(screen.getByLabelText('Edge'))
  await user.type(await screen.findByLabelText(/Step size for/), '1')
  await user.click(screen.getByRole('button', { name: 'Generate' }))
  await screen.findByText(/1 draft case created/)
  expect(screen.getByRole('link', { name: /TC-1/ }).getAttribute('href')).toBe('/projects/' + project.id + '/cases/k1')
  screen.getByText(/needs an approved model route/)
})

test('editing a case saves a successor with the current tag and keeps citations', async () => {
  const user = userEvent.setup()
  const edited: TestCase = { ...testCase, head: { ...testCase.head, revision: 2, origin: 'edited', title: 'Slow page' } }
  mount('/projects/' + project.id + '/cases/k1', (url, init) => {
    if (url === P + '/cases/k1') return Response.json(testCase, { headers: { ETag: '"c1"' } })
    if (url === P + '/cases/k1/versions') {
      expect(new Headers(init?.headers).get('If-Match')).toBe('"c1"')
      const body = JSON.parse(String(init?.body))
      expect(body.title).toBe('Slow page')
      expect(body.steps[0].sourceClauseIds).toEqual(['c1'])
      return Response.json(edited, { headers: { ETag: '"c2"' } })
    }
    return undefined
  })
  await screen.findByText(/“The page must load within 2 seconds.”/)
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  const title = screen.getByLabelText('Title')
  await user.clear(title)
  await user.type(title, 'Slow page')
  await user.click(screen.getByRole('button', { name: 'Save revision' }))
  await screen.findByRole('heading', { name: /TC-1 · Slow page/ })
})
