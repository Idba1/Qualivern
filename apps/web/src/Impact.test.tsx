// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy, type BaselineImpact, type Impact, type ImpactSummary } from './api'

const session = {
  displayName: 'Jamie Reviewer', userId: 'jamie', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const project = {
  id: '11111111-1111-4111-8111-111111111111', name: 'Refunds', description: null,
  governancePolicyId: independentPolicy, roles: ['member', 'independent_reviewer'], version: 1,
}
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()

const summary = (step: number, overrides: Partial<ImpactSummary> = {}): ImpactSummary => ({
  id: 'i' + step, baselineId: 'b2', previousBaselineId: 'b1', requirementId: 'r1', requirementCode: 'REQ-1',
  oldRevision: 1, newRevision: 2, newVersionId: 'v2', caseId: 'k1', caseCode: 'TC-1', caseTitle: 'Refund boundary',
  caseRevision: 1, step, assertionId: 'a' + step, method: 'impact-v1',
  prior: { class: 'supported', reason: 'rule_agrees' }, current: null, disposition: 'unmapped', outcome: 'unmapped',
  state: 'needs_reconciliation', latestReconciliation: null, canReconcile: true, createdAt: '2026-12-21T10:00:00Z',
  ...overrides,
})
const baselineImpact: BaselineImpact = {
  baseline: { id: 'b2', sequence: 2, current: true, previousBaselineId: 'b1', createdAt: '2026-12-21T10:00:00Z' },
  totals: { equivalent: 1, changed: 0, indeterminate: 0, removed: 0, unmapped: 1, clarificationRequested: 0 },
  requirements: [{ requirementId: 'r1', code: 'REQ-1', newVersionId: 'v2', newRevision: 2, clauses: [
    { id: 'n1', ordinal: 1, text: 'The system shall approve refunds of at most 10000 BDT.' },
    { id: 'n2', ordinal: 2, text: 'The receipt shows the refund number' }] }],
  items: [summary(1), summary(2, { caseCode: 'TC-2', caseId: 'k2', caseTitle: 'Receipt', current: { class: 'supported',
    reason: 'verbatim_criterion' }, prior: { class: 'supported', reason: 'verbatim_criterion' }, disposition: 'equivalent',
    outcome: 'equivalent', state: 'compared', canReconcile: false })],
}
const detail: Impact = {
  ...summary(1), evidence: { expected: 'Rule is violated: 6000 BDT. Expect: Reject the refund', input: { value: '6000', unit: 'BDT' } },
  evidenceHash: 'h'.repeat(64), reconciliations: [],
  links: [{ oldClauseId: 'o1', oldText: 'The system shall approve refunds of at most 5000 BDT.', newClauseId: null,
    newText: null, relation: 'unmapped', reconciliationId: null }],
}

function mount(path: string, handle: (url: string, init?: RequestInit) => Response | undefined) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const json = (data: unknown) => Response.json(data, { headers: { ETag: '"t1"' } })
    if (url === '/api/v1/auth/session') return json(session)
    if (url === '/api/v1/auth/csrf') return json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return json(defaults)
    if (url === P) return json(project)
    const handled = handle(url, init)
    if (handled) return handled
    throw new Error('Unexpected request ' + url)
  })
  render(<RouterProvider router={createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })}/>)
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

test('baseline impact lists each comparison with its old and new truth', async () => {
  mount('/projects/' + project.id + '/baselines/b2/impact', url =>
    url === P + '/baselines/b2/impact' ? Response.json(baselineImpact) : undefined)
  const totals = await screen.findByLabelText('Impact totals')
  expect(totals.textContent).toContain('Needs reconciliation1')
  expect(totals.textContent).toContain('Unchanged1')
  screen.getByRole('link', { name: /TC-1 step 1/ })
  screen.getByText(/Awaiting an independent reviewer/)
  screen.getByText(/Before: Supported: restates the acceptance criterion\. After: Supported: restates the acceptance criterion/)
})

test('a reviewer maps a changed clause and the recomputed outcome replaces the form', async () => {
  const user = userEvent.setup()
  const reconciled: Impact = { ...detail, state: 'reconciled', outcome: 'changed', canReconcile: false,
    current: { class: 'contradicted', reason: 'rule_contradicts' },
    links: [...detail.links, { oldClauseId: 'o1', oldText: detail.links[0]!.oldText, newClauseId: 'n1',
      newText: baselineImpact.requirements[0]!.clauses[0]!.text, relation: 'replaced', reconciliationId: 'rc1' }],
    reconciliations: [{ id: 'rc1', decision: 'map', reason: 'V2 raises the cap.', disposition: 'changed',
      current: { class: 'contradicted', reason: 'rule_contradicts' }, reviewerName: 'Jamie Reviewer', createdAt: '2026-12-21T11:00:00Z' }] }
  mount('/projects/' + project.id + '/impact/i1', (url, init) => {
    if (url === P + '/impact/i1') return Response.json(detail)
    if (url === P + '/baselines/b2/impact') return Response.json(baselineImpact)
    if (url === P + '/impact/i1/reconciliations' && init?.method === 'POST') {
      expect(JSON.parse(String(init.body))).toEqual({ decision: 'map', reason: 'V2 raises the cap.',
        mappings: [{ oldClauseId: 'o1', newClauseId: 'n1' }] })
      return Response.json(reconciled, { status: 201 })
    }
    return undefined
  })
  await screen.findByText('Same input in both: 6000 BDT')
  const save = screen.getByRole('button', { name: 'Save mapping' }) as HTMLButtonElement
  await user.type(screen.getByLabelText('Reason'), 'V2 raises the cap.')
  expect(save.disabled).toBe(true)
  await user.selectOptions(await screen.findByLabelText(/Replacement for/), 'n1')
  expect(save.disabled).toBe(false)
  await user.click(save)
  await screen.findByText(/Reconciled by an independent reviewer/)
  screen.getByText(/After, under revision 2: Contradicted: the confirmed rule gives a different outcome/)
  expect(screen.queryByRole('button', { name: 'Save mapping' })).toBeNull()
  screen.getByText(/Mapped by Jamie Reviewer · Changed · V2 raises the cap\./)
  // The superseded activation link is hidden. Only the reviewer's replacement link shows.
  expect(screen.queryByText('Unmapped')).toBeNull()
  screen.getByText('Replaced')
})
