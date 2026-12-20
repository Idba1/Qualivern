// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import {
  defaults, independentPolicy, type CaseReviewDetail, type FrozenClause, type Generation, type Requirement, type Revision, type TestCase, type Validation,
} from './api'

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

function mount(path: string, handle: (url: string, init?: RequestInit) => Response | undefined, roles = project.roles) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const json = (data: unknown, status = 200) => Response.json(data, { status, headers: { ETag: '"t1"' } })
    if (url === '/api/v1/auth/session') return json(session)
    if (url === '/api/v1/auth/csrf') return json({ csrfToken: 'challenge' })
    if (url === '/api/v1/me/appearance') return json(defaults)
    if (url === P) return json({ ...project, roles })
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
    comparator: '<=', threshold: '2', unit: 'seconds', consequence: 'Page usable', otherwise: null, reason: null, reviewerName: 'Jamie',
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
const testCase: TestCase = { id: 'k1', code: 'TC-1', projectId: project.id, requirementId: 'r1', requirementCode: 'REQ-1', approvedSourceRevision: 1,
  archivedAt: null, reviewState: 'draft', generation: { id: 'g1', route: 'rules_only', method: 'rules-v1', createdAt: '2026-12-20T11:00:00Z' },
  head: { id: 'cv1', revision: 1, previousId: null, origin: 'rule_example', category: 'boundary', title: summary.title, priority: null,
    contentHash: 'c'.repeat(64), sourceRevision: 1, sourceVersionId: 'v1', createdAt: '2026-12-20T11:00:00Z', preconditions: null,
    steps: [{ ordinal: 1, action: 'Enter Page requested', testData: [{ name: 'Page requested', value: '3 seconds' }],
      assertion: { expected: 'Page usable does not happen', input: { value: '3' }, predicate: { holds: false },
        sources: [{ clauseId: 'c1', kind: 'rule', start: 0, end: 36, text: 'The page must load within 2 seconds.' }] } }] },
  revisions: [], latestValidation: null, reviews: [] }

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
      expect(body.steps[0].claim).toEqual({ value: '4', unit: 'seconds', expects: 'otherwise' })
      return Response.json(edited, { headers: { ETag: '"c2"' } })
    }
    return undefined
  })
  await screen.findByText(/“The page must load within 2 seconds.”/)
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  const title = screen.getByLabelText('Title')
  await user.clear(title)
  await user.type(title, 'Slow page')
  await user.selectOptions(screen.getByLabelText(/Rule outcome/), 'consequence')
  await user.clear(screen.getByLabelText('Page requested'))
  await user.type(screen.getByLabelText('Page requested'), '4 seconds')
  expect((screen.getByLabelText(/Rule outcome/) as HTMLSelectElement).value).toBe('')
  await user.selectOptions(screen.getByLabelText(/Rule outcome/), 'otherwise')
  await user.click(screen.getByRole('button', { name: 'Save revision' }))
  await screen.findByRole('heading', { name: /TC-1 · Slow page/ })
})

const validation: Validation = { id: 'val1', caseId: 'k1', caseVersionId: 'cv1', attempt: 1, caseRevision: 1,
    sourceVersionId: 'v1', baselineId: 'b1', method: 'rules-v2', origin: 'deterministic', outcome: 'held',
    inputHash: 'd'.repeat(64), current: true, requestedByName: 'Avery Author', createdAt: '2026-12-20T12:00:00Z',
    caseCode: 'TC-1', advice: { status: 'disabled', reason: 'model_route_required', items: [] },
    findings: [{ ordinal: 1, step: 1, assertionId: 'a1', clauseId: null, origin: 'deterministic', class: 'held',
      reasonCode: 'one_way_rule', blocking: false, evidence: { claim: { value: '3', unit: 'seconds', expects: 'not_consequence' },
        rules: [{ condition: 'Page requested', comparator: '<=', threshold: '2', unit: 'seconds', consequence: 'Page usable',
          otherwise: null, holds: false }] } }] }

test('an author validates the head revision and sees findings by step without any AI advice', async () => {
  const user = userEvent.setup()
  mount('/projects/' + project.id + '/cases/k1', (url, init) => {
    if (url === P + '/cases/k1') return Response.json(testCase, { headers: { ETag: '"c1"' } })
    if (url === P + '/cases/k1/validations' && init?.method === 'POST') {
      expect(JSON.parse(String(init.body))).toEqual({ caseVersionId: 'cv1' })
      expect(new Headers(init.headers).get('Idempotency-Key')).toBeTruthy()
      return Response.json(validation, { status: 201 })
    }
    if (url === P + '/cases/k1/validations') return Response.json({ items: [validation] })
    if (url === P + '/validations/val1') return Response.json(validation)
    return undefined
  })
  await screen.findByText('Not validated yet.')
  await user.click(screen.getByRole('button', { name: 'Validate' }))
  await screen.findByText(/The rule states no outcome for when it does not hold/)
  screen.getByText('Held for a person', { selector: '.outcome-held' })
  screen.getByText(/Rule: Page requested: <= 2 seconds, then Page usable/)
  screen.getByText(/AI advice: disabled/)
  // The attempt already covers this revision, so running it again is pointless.
  expect((screen.getByRole('button', { name: 'Validate again' }) as HTMLButtonElement).disabled).toBe(true)
  await user.click(screen.getByRole('button', { name: 'All attempts' }))
  await screen.findByRole('button', { name: /Attempt 1 · revision 1 · Held for a person/ })
  await user.click(screen.getByRole('button', { name: 'Edit' }))
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  await screen.findByText(/The rule states no outcome/)
})

test('an out-of-date attempt is labelled and cannot clear the newer revision', async () => {
  const stale = { id: 'val0', caseId: 'k1', caseVersionId: 'cv0', attempt: 1, caseRevision: 1, sourceVersionId: 'v1',
    baselineId: 'b1', method: 'rules-v1', origin: 'deterministic' as const, outcome: 'clear' as const, inputHash: 'e'.repeat(64),
    current: false, requestedByName: 'Avery Author', createdAt: '2026-12-20T12:00:00Z' }
  mount('/projects/' + project.id + '/cases/k1', url => {
    if (url === P + '/cases/k1') return Response.json({ ...testCase, latestValidation: stale }, { headers: { ETag: '"c1"' } })
    if (url === P + '/validations/val0') return Response.json({ ...stale, caseCode: 'TC-1', findings: [],
      advice: { status: 'disabled', reason: 'model_route_required', items: [] } })
    return undefined
  })
  await screen.findByText(/This attempt is out of date/)
  expect((screen.getByRole('button', { name: 'Validate again' }) as HTMLButtonElement).disabled).toBe(false)
})

test('a reviewer can inspect the original assertion and span without being able to validate', async () => {
  const latest = { id: 'val1', caseVersionId: 'cv1', attempt: 1, caseRevision: 1, outcome: 'blocked', current: true }
  mount('/projects/' + project.id + '/cases/k1', url => {
    if (url === P + '/cases/k1') return Response.json({ ...testCase, latestValidation: latest })
    if (url === P + '/validations/val1') return Response.json({ ...latest, method: 'rules-v2',
      findings: [{ ordinal: 1, step: 1, class: 'unsupported', reasonCode: 'value_not_in_source',
        evidence: { expected: 'Page usable in 9 seconds', values: ['9'],
          sources: testCase.head.steps[0]!.assertion.sources } }] })
  }, ['member', 'independent_reviewer'])
  await screen.findByText(/Expected at validation: Page usable in 9 seconds/)
  screen.getByText(/span 0–36/)
  screen.getByText(/Values without a source: 9/)
  expect(screen.queryByRole('button', { name: /^Validate/ })).toBeNull()
})

test('a concurrent edit prompts the author to reload before validating the new revision', async () => {
  const user = userEvent.setup()
  let revision = 1
  mount('/projects/' + project.id + '/cases/k1', (url, init) => {
    if (url === P + '/cases/k1') return Response.json({ ...testCase, head: { ...testCase.head,
      revision, id: 'cv' + revision, title: 'Page timing ' + revision } })
    if (url === P + '/cases/k1/validations') {
      expect(JSON.parse(String(init?.body))).toEqual({ caseVersionId: 'cv1' })
      revision = 2
      return Response.json({ code: 'case_version_not_current' }, { status: 409 })
    }
  })
  await user.click(await screen.findByRole('button', { name: 'Validate' }))
  await user.click(await screen.findByRole('button', { name: 'Reload case' }))
  await screen.findByRole('heading', { name: 'TC-1 · Page timing 2' })
  screen.getByText('Not validated yet.')
})

const review: CaseReviewDetail = {
  review: { id: 'review1', caseId: 'k1', caseCode: 'TC-1', caseVersionId: 'cv1', caseRevision: 1, validationId: 'val1',
    validationOutcome: 'held', submittedAt: validation.createdAt, submittedByName: session.displayName, current: true,
    contentHash: testCase.head.contentHash, baselineId: 'b1', snapshotHash: 'e'.repeat(64), title: summary.title,
    state: 'awaiting_review', decision: null },
  proposed: testCase.head, previous: null, generationMethod: 'rules-v1', validation, evidenceComplete: true,
  canReview: true, canApprove: false, assessments: [],
}
const reviewerRoles = ['member', 'independent_reviewer']
const queue = '/projects/' + project.id + '/reviews'
const tagged = (value: unknown) => Response.json(value, { headers: { ETag: '"review-tag"' } })

test('an author can submit a held snapshot for assessment and read it without decision controls', async () => {
  const user = userEvent.setup()
  const submitted = { ...review, canReview: false }
  mount('/projects/' + project.id + '/cases/k1', (url, init) => {
    if (url === P + '/cases/k1') return tagged({ ...testCase, latestValidation: validation })
    if (url === P + '/validations/val1') return Response.json(validation)
    if (url === P + '/validations/val1/submissions') {
      expect(JSON.parse(String(init?.body))).toEqual({ caseVersionId: 'cv1' })
      expect(new Headers(init?.headers).get('Idempotency-Key')).toBeTruthy()
      return tagged(submitted)
    }
    if (url === P + '/reviews/review1') return tagged(submitted)
  })
  await user.click(await screen.findByRole('button', { name: 'Submit for assessment' }))
  await screen.findByText('This is the first revision.')
  expect(screen.queryByLabelText('Decision reason')).toBeNull()
})

test('queue uses the filtered total and records human evidence without enabling approval', async () => {
  const user = userEvent.setup()
  mount(queue, (url, init) => {
    if (url === P + '/reviews') return Response.json({ total: 31, items: [review.review], nextCursor: 'next' })
    if (url === P + '/reviews?outcome=held') return Response.json({ total: 1, items: [review.review], nextCursor: null })
    if (url === P + '/reviews/review1') return tagged(review)
    if (url === P + '/reviews/review1/assessments') {
      expect(new Headers(init?.headers).get('If-Match')).toBe('"review-tag"')
      const note = JSON.parse(String(init?.body))
      expect(note).toEqual({ findingOrdinal: 1, interpretation: 'Ambiguous', evidence: 'Rule one', reason: 'No fallback' })
      return Response.json({ ...review, assessments: [{ ...note, createdAt: validation.createdAt, reviewerName: 'Jamie' }] },
        { headers: { ETag: '"updated"' } })
    }
  }, reviewerRoles)
  await screen.findByText('31 pending reviews')
  await user.selectOptions(screen.getByLabelText('Validation'), 'held')
  await screen.findByText('1 pending review')
  await user.click(screen.getByRole('link', { name: /TC-1/ }))
  await user.type(await screen.findByLabelText('Interpretation'), 'Ambiguous')
  await user.type(screen.getByLabelText('Evidence'), 'Rule one')
  await user.type(screen.getByLabelText('Assessment reason'), 'No fallback')
  await user.click(screen.getByRole('button', { name: 'Record assessment' }))
  await screen.findByText('Human assessment · finding 1')
  await user.type(screen.getByLabelText('Decision reason'), 'Clarify')
  expect((screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(true)
  expect((screen.getByRole('button', { name: 'Request changes' }) as HTMLButtonElement).disabled).toBe(false)
})

test('approval requires fresh confirmation after a reason edit and locks a stale review', async () => {
  const user = userEvent.setup()
  const write = vi.fn()
  mount(queue + '/review1', (url, init) => {
    if (url === P + '/reviews/review1') return tagged({ ...review, canApprove: true,
      review: { ...review.review, validationOutcome: 'clear' }, validation: { ...validation, outcome: 'clear', findings: [] } })
    if (url === P + '/reviews/review1/decisions') {
      write(JSON.parse(String(init?.body)), new Headers(init?.headers).get('If-Match'))
      return Response.json({ code: 'stale' }, { status: 412 })
    }
  }, reviewerRoles)
  const input = await screen.findByLabelText('Decision reason')
  const click = (name: string) => user.click(screen.getByRole('button', { name }))
  await user.type(input, 'Checked')
  await click('Reject')
  await click('Cancel')
  await click('Approve')
  await user.type(input, ' span')
  expect(screen.queryByRole('button', { name: 'Confirm approval' })).toBeNull()
  expect(write).not.toHaveBeenCalled()
  await click('Approve')
  await click('Confirm approval')
  await screen.findByText('Reload snapshot')
  expect(write).toHaveBeenCalledWith({ outcome: 'approved', reason: 'Checked span', confirmedReason: 'Checked span' }, '"review-tag"')
  expect((screen.getByRole('button', { name: 'Confirm approval' }) as HTMLButtonElement).disabled).toBe(true)
})

test('a stale case explains why and rebasing sends the seen revision with its tag', async () => {
  const user = userEvent.setup()
  const stale = { ...testCase, approvedSourceRevision: 2 }
  const rebased = { ...stale, head: { ...testCase.head, id: 'cv2', revision: 2, origin: 'rebased' as const, sourceRevision: 2,
    sourceVersionId: 'v2' } }
  mount('/projects/' + project.id + '/cases/k1', (url, init) => {
    if (url === P + '/cases/k1') return Response.json(stale, { headers: { ETag: '"c1"' } })
    if (url === P + '/cases/k1/rebases' && init?.method === 'POST') {
      expect(JSON.parse(String(init.body))).toEqual({ caseVersionId: 'cv1' })
      expect(new Headers(init.headers).get('If-Match')).toBe('"c1"')
      return Response.json({ type: 'about:blank', status: 409, code: 'reconciliation_required', title: 'Conflict',
        correlationId: 'x' }, { status: 409 })
    }
    return undefined
  })
  await screen.findByText(/but revision 2 is\s+now approved/)
  await user.click(screen.getByRole('button', { name: 'Rebase onto revision 2' }))
  await screen.findByText(/An independent reviewer must reconcile it on the Traceability page first/)
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url === P + '/cases/k1/rebases' && init?.method === 'POST')
      return Response.json(rebased, { headers: { ETag: '"c2"' } })
    throw new Error('Unexpected request ' + url)
  })
  await user.click(screen.getByRole('button', { name: 'Rebase onto revision 2' }))
  await screen.findByText(/Revision 2 · Boundary · Rebased/)
  expect(screen.queryByRole('button', { name: /Rebase onto/ })).toBeNull()
})
