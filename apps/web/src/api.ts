export type Session = {
  userId: string
  displayName: string
  expiresAt: string
  canCreateProject: boolean
  governancePolicyIds: string[]
}
export const modes = ['system', 'light', 'dark'] as const
export const accents = ['indigo', 'blue', 'teal', 'forest', 'plum', 'rose', 'amber', 'slate'] as const
export const backgrounds = ['default', 'soft_tint', 'minimal'] as const
export type Appearance = {
  mode: typeof modes[number]
  accent: typeof accents[number]
  background: typeof backgrounds[number]
  deviceColor: boolean
}
export const defaults: Appearance = { mode: 'system', accent: 'indigo', background: 'default', deviceColor: false }
export const independentPolicy = '92f40fc9-ef27-466e-92b3-06a17c3ca3a7'

export type Settings = { name: string; description: string | null }
export type Project = Settings & { id: string; governancePolicyId: string; roles: string[] }
export type Dashboard = {
  projectId: string
  evaluationState: 'unevaluated' | 'evidence_available'
  requirementCount: number
  caseCount: number
  qrs: null
  overrideAllowed: false
}
export type Grant = { state: 'active' | 'revoked'; roles: string[] }
export type Membership = Grant & { id: string; userId: string; projectId: string; displayName: string }
export type Page<T> = { items: T[]; nextCursor: string | null }

export const requirementKinds = ['story', 'feature', 'requirement'] as const
export const priorities = ['low', 'medium', 'high', 'critical'] as const
export type RequirementInput = {
  title: string; kind: typeof requirementKinds[number]; priority: typeof priorities[number]
  body: string; sourceRef: string | null; criteria: string[]
}
export type ReviewState = 'draft' | 'awaiting_review' | 'approved' | 'returned' | 'rejected'
export type RevisionState = 'draft' | 'submitted' | 'approved' | 'returned' | 'rejected'
export type RequirementSummary = Omit<RequirementInput, 'body' | 'sourceRef' | 'criteria'> & {
  id: string; code: string; revision: number; reviewState: ReviewState; updatedAt: string
}
export type RuleProposal = { comparator: string; bound: string; unit: string; phrase: string }
export type Clause = { ordinal: number; source: string; start: number; end: number; text: string
  mode: 'formal_candidate' | 'informal'; proposal: RuleProposal | null }
export const comparators = ['<', '<=', '>', '>=', '='] as const
export type RuleDecision = { id: string; decision: 'confirmed' | 'informal'; condition: string | null
  comparator: typeof comparators[number] | null; threshold: string | null; unit: string | null
  consequence: string | null; otherwise: string | null; reason: string | null; reviewerName: string; decidedAt: string }
export type ReviewDecision = { outcome: 'approved' | 'returned' | 'rejected'; reason: string; reviewerName: string
  decidedAt: string; contentHash: string; replacedRevision: number | null }
export type FrozenClause = Omit<Clause, 'text'> & { id: string; lineageId: string; textHash: string
  ruleDecision: RuleDecision | null }
export type Question = { id: string; ordinal: number; clause: number; kind: string; term: string; prompt: string
  required: boolean; status: 'open' | 'deferred' | 'answered'; response: string | null; sourceRef: string | null }
export type Analysis = { id: string; versionId: string; createdAt: string; method: string; actors: string[]
  conditions: string[]; inputs: string[]; expectedBehavior: string[]; clauses: Clause[]; insufficientSource: boolean
  clarifications: { response: string; sourceRef: string | null }[]; questions: Question[] }
export type RevisionSummary = Omit<RequirementInput, 'body' | 'sourceRef' | 'criteria'> & {
  id: string; revision: number; previousId: string | null; state: RevisionState
  contentHash: string; createdAt: string; submittedAt: string | null
}
export type Revision = RevisionSummary & RequirementInput & { frozenClauses: FrozenClause[]; decision: ReviewDecision | null }
export type Requirement = {
  id: string; code: string; projectId: string; reviewState: ReviewState; approvedRevision: number | null
  generationEligible: boolean; viewer: { author: boolean; reviewer: boolean; independent: boolean }; head: Revision; analysis: Analysis | null; revisions: RevisionSummary[]
}
export type Resource<T> = { value: T; tag: string | null }

type Problem = { code?: string; errors?: { pointer: string; code: string }[] }
const messages: Record<number, string> = {
  400: 'This request could not be processed. Refresh and try again.',
  401: 'Your session ended. Sign in again.',
  403: 'You do not have permission to do this.',
  404: 'This workspace or record is unavailable to your account.',
  409: 'This request conflicts with a change or pending operation. Check the current record before retrying.',
  412: 'This record changed while you were editing.',
  422: 'Check the highlighted fields and try again.',
  428: 'Reload this record before editing.',
  429: 'Too many requests. Wait a moment before trying again.',
}

export class RequestError extends Error {
  constructor(public status: number, public problem: Problem = {}) {
    super(messages[status] ?? 'Could not reach the service. Check your connection and try again.')
  }
  field(name: string) {
    return this.problem.errors?.find(item => item.pointer === '/' + name)?.code
  }
}

export function failure(error: unknown) {
  return error instanceof RequestError ? error : new RequestError(0)
}

type Write = { method: 'POST' | 'PUT' | 'DELETE'; body?: string; key?: string; tag?: string }
const base = '/api/v1'
export const sessionEnded = 'qv:session-ended'

// The browser owns the HttpOnly cookie. The challenge lives only in this closure.
// A new closure for each session prevents stale forms from borrowing another login's token.
export function makeClient(csrfToken?: string) {
  async function request<T>(path: string, write?: Write, signal?: AbortSignal): Promise<Resource<T>> {
    const headers = new Headers({ Accept: 'application/json, application/problem+json' })
    if (write) {
      if (!csrfToken) throw new RequestError(403)
      headers.set('X-CSRF-Token', csrfToken)
      if (write.body !== undefined) headers.set('Content-Type', 'application/json')
      if (write.key) headers.set('Idempotency-Key', write.key)
      if (write.tag) headers.set('If-Match', write.tag)
    }
    const timeout = AbortSignal.timeout(25000)
    const response = await fetch(base + path, {
      method: write?.method ?? 'GET', body: write?.body, headers,
      credentials: 'same-origin', mode: 'same-origin', cache: 'no-store', redirect: 'error',
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    })
    if (!response.ok) {
      if (response.status === 401 && csrfToken && (!path.startsWith('/auth/') || path === '/auth/oauth/links')) {
        window.dispatchEvent(new Event(sessionEnded))
      }
      const problem = await response.json().catch(() => ({}))
      throw new RequestError(response.status, problem ?? {})
    }
    return { value: response.status === 204 ? undefined : await response.json(), tag: response.headers.get('ETag') }
  }
  return request
}
export type Client = ReturnType<typeof makeClient>
export const guest = makeClient()
export async function browserClient(signal?: AbortSignal) {
  const { value } = await guest<{ csrfToken: string }>('/auth/csrf', undefined, signal)
  return makeClient(value.csrfToken)
}

// Replacements use PUT. Commands that create a successor (M02) POST with a tag.
export function newIntent(method?: 'POST') {
  let prior: { fingerprint: string; key: string } | undefined
  return (path: string, payload: unknown, tag?: string): Write => {
    const body = JSON.stringify(payload)
    const fingerprint = JSON.stringify([path, body, tag])
    if (prior?.fingerprint !== fingerprint) prior = { fingerprint, key: crypto.randomUUID() }
    return { method: method ?? (tag ? 'PUT' : 'POST'), body, key: prior.key, tag }
  }
}

// M03 rule-based generation. Model suggestions stay disabled until D3.
export const caseCategories = ['functional', 'negative', 'boundary', 'edge'] as const
export type CaseCategory = typeof caseCategories[number]
export type CaseOrigin = 'rule_example' | 'criterion' | 'edited' | 'rebased'
export type CaseSummary = { id: string; code: string; requirementCode: string; revision: number; category: CaseCategory
  origin: CaseOrigin; title: string; priority: typeof priorities[number] | null; archived: boolean; updatedAt: string }
export type GenerationSkip = { category: CaseCategory | null; clauseId: string | null
  reason: 'step_required' | 'model_route_required' | 'partition_not_applicable' | 'duplicate'; caseCode?: string }
export type Generation = { id: string; projectId: string; requirementId: string; requirementCode: string; versionId: string
  revision: number; baselineId: string; route: 'rules_only'; method: string; categories: CaseCategory[]
  steps: Record<string, string>; createdAt: string; cases: CaseSummary[]; coverage: Record<string, number>
  skipped: GenerationSkip[] }
export type DataItem = { name: string; value: string }
export type CaseSource = { clauseId: string; kind: 'rule' | 'criterion' | 'author'; start: number; end: number; text: string }
export type CaseStep = { ordinal: number; action: string; testData: DataItem[]
  assertion: { expected: string; input: Record<string, unknown> | null; predicate: Record<string, unknown> | null; sources: CaseSource[] } }
export type CaseRevisionSummary = { id: string; revision: number; previousId: string | null; origin: CaseOrigin
  category: CaseCategory; title: string; priority: typeof priorities[number] | null; contentHash: string
  sourceRevision: number; sourceVersionId: string; createdAt: string }
export type CaseRevision = CaseRevisionSummary & { preconditions: string | null; steps: CaseStep[] }
export type TestCase = { id: string; code: string; projectId: string; requirementId: string; requirementCode: string
  approvedSourceRevision: number | null
  archivedAt: string | null; reviewState: 'draft' | CaseReview['state']; reviews: CaseReview[]
  generation: { id: string; route: string; method: string; createdAt: string }
  head: CaseRevision; revisions: CaseRevisionSummary[]; latestValidation: ValidationSummary | null }
export type Claim = { value: string; unit: string; expects: 'consequence' | 'otherwise' | 'not_consequence' }
export type CaseInput = { title: string; priority: typeof priorities[number] | null; preconditions: string | null
  steps: { action: string; testData: DataItem[]; expected: string; sourceClauseIds: string[]; claim?: Claim }[] }
export type FindingClass = 'structural' | 'unsupported' | 'contradicted' | 'held' | 'supported'
export type ValidationSummary = { id: string; caseId: string; caseVersionId: string; attempt: number; caseRevision: number
  sourceVersionId: string; baselineId: string; method: string; origin: 'deterministic'; outcome: 'blocked' | 'held' | 'clear'
  inputHash: string; current: boolean; requestedByName: string | null; createdAt: string }
export type FindingRule = { condition: string; comparator: string; threshold: string; unit: string; consequence: string
  otherwise: string | null; holds?: boolean }
export type ValidationFinding = { ordinal: number; step: number | null; assertionId: string | null; clauseId: string | null
  origin: 'deterministic'; class: FindingClass; reasonCode: string; blocking: boolean
  evidence: { expected?: string | null; sources?: CaseSource[]; claim?: Claim | null; rules?: FindingRule[]
    testData?: DataItem[]; values?: string[] } }
export type Validation = ValidationSummary & { caseCode: string; findings: ValidationFinding[]
  advice: { status: 'disabled'; reason: string; items: never[] } }

export type CaseDisposition = 'approved' | 'returned' | 'rejected'
export type CaseReview = {
  id: string; caseId: string; caseCode: string; title: string; caseVersionId: string; caseRevision: number
  contentHash: string; validationId: string; baselineId: string; validationOutcome: 'clear' | 'held'
  snapshotHash: string; current: boolean; submittedByName: string; submittedAt: string
  state: 'awaiting_review' | CaseDisposition
  decision: { outcome: CaseDisposition; reviewerName: string; reason: string; decidedAt: string } | null
}
export type Assessment = { findingOrdinal: number; interpretation: string; evidence: string; reason: string
  reviewerName: string; createdAt: string }
export type CaseReviewDetail = { review: CaseReview; proposed: CaseRevision; previous: CaseRevision | null
  generationMethod: string; validation: Validation; evidenceComplete: boolean; canReview: boolean
  canApprove: boolean; assessments: Assessment[] }

export const ruleText = (rule: { condition: string | null; comparator: string | null; threshold: string | null
  unit: string | null; consequence: string | null; otherwise: string | null }) =>
  `${rule.condition}: ${rule.comparator} ${rule.threshold} ${rule.unit}, then ${rule.consequence}` +
  (rule.otherwise ? `. Otherwise ${rule.otherwise}` : '')

export type TraceState = 'approved' | 'blocked' | 'stale' | 'pending'
export type TraceBaseline = { id: string; sequence: number; current: boolean; createdAt: string }
export type TraceCase = { automation?: string[]; id: string; code: string; title: string; category: string; revision: number; sourceRevision: number
  state: TraceState; reason: string; validation: { id: string; outcome: 'blocked' | 'held' | 'clear'; current: boolean } | null
  run: { id: string; code: string; state: RunState; outcome: RunOutcome | null; defects: DefectLink[] } | null }
export type TraceClause = { id: string; ordinal: number; source: string; text: string; rule: 'confirmed' | 'informal' | null
  covered: boolean; cases: { caseId: string; caseCode: string; state: TraceState; steps: number[] }[] }
export type TraceRequirement = { requirementId: string; code: string; title: string; versionId: string; revision: number
  clauses: TraceClause[]; cases: TraceCase[]; unresolved: { caseCode: string; step: number; clauseId: string }[] }
export type Trace = { baseline: TraceBaseline | null; baselines: TraceBaseline[]
  totals: Record<'requirements' | 'clauses' | 'uncovered' | 'cases' | 'unresolved' | TraceState, number>
  requirements: TraceRequirement[]; export: { status: 'disabled'; reason: string } }

export type ImpactTruth = { class: FindingClass; reason: string }
export type ImpactOutcome = 'equivalent' | 'changed' | 'indeterminate' | 'removed' | 'unmapped'
export type ImpactState = 'compared' | 'needs_reconciliation' | 'clarification_requested' | 'reconciled'
export type ImpactSummary = { id: string; baselineId: string; previousBaselineId: string; requirementId: string
  requirementCode: string; oldRevision: number; newRevision: number; newVersionId: string; caseId: string; caseCode: string
  caseTitle: string; caseRevision: number; step: number; assertionId: string; method: string; prior: ImpactTruth
  current: ImpactTruth | null; disposition: 'equivalent' | 'changed' | 'indeterminate' | 'unmapped'; outcome: ImpactOutcome
  state: ImpactState; latestReconciliation: { decision: 'map' | 'clarify'; reason: string; disposition: string | null
    reviewerName: string | null; createdAt: string } | null; canReconcile: boolean; createdAt: string }
export type ImpactLink = { oldClauseId: string; oldText: string | null; newClauseId: string | null; newText: string | null
  relation: 'unchanged' | 'unmapped' | 'replaced' | 'removed'; reconciliationId: string | null }
export type Impact = ImpactSummary & { evidence: { expected?: string; input?: { value?: string; unit?: string } | null }
  evidenceHash: string; links: ImpactLink[]
  reconciliations: { id: string; decision: 'map' | 'clarify'; reason: string; disposition: string | null
    current: ImpactTruth | null; reviewerName: string | null; createdAt: string }[] }
export type BaselineImpact = { baseline: { id: string; sequence: number; current: boolean; previousBaselineId: string | null
  createdAt: string }
  totals: Record<'equivalent' | 'changed' | 'indeterminate' | 'removed' | 'unmapped' | 'clarificationRequested', number>
  requirements: { requirementId: string; code: string; newVersionId: string; newRevision: number
    clauses: { id: string; ordinal: number; text: string }[] }[]
  items: ImpactSummary[] }

// M07 manual runs. Evidence upload stays disabled until D4 storage controls exist.
export type RunState = 'assigned' | 'in_progress' | 'completed'
export type RunOutcome = 'passed' | 'failed' | 'incomplete'
export type StepStatus = 'passed' | 'failed' | 'blocked' | 'skipped'
export type RunPerson = { membershipId: string; displayName: string | null }
export type LibraryItem = { caseId: string; caseCode: string; requirementCode: string; caseVersionId: string
  revision: number; title: string; category: CaseCategory; priority: string | null; openRuns: number }
export type RunSummary = { id: string; code: string; state: RunState; outcome: RunOutcome | null; assignee: RunPerson
  caseCount: number; baselineId: string; createdAt: string; finishedAt: string | null }
export type RunTotals = Record<'steps' | 'passed' | 'failed' | 'blocked' | 'skipped' | 'unrecorded', number>
export type StepAttempt = { receipt?: string | null; id: string; attempt: number; status: StepStatus; expected: string; actual: string | null
  reason: string | null; recordedBy: string | null; createdAt: string }
export type RunStep = { stepId: string; ordinal: number; action: string; testData: DataItem[]; expected: string
  attempts: StepAttempt[]; result: StepAttempt | null; defect: DefectLink | null }
export type RunCase = { runCaseId: string; caseId: string; caseCode: string; caseVersionId: string; revision: number
  title: string; preconditions: string | null; approved: boolean; steps: RunStep[] }
export type Run = { id: string; code: string; channel: 'manual'; state: RunState; outcome: RunOutcome | null
  baseline: { id: string; sequence: number; current: boolean }; requestedBy: RunPerson; assignee: RunPerson
  createdAt: string; finishedAt: string | null; totals: RunTotals
  summary: { totals: RunTotals; unresolved: { caseCode: string; runCaseId: string; stepId: string; step: number
    status: 'failed' | 'blocked' | 'skipped' | 'unrecorded' }[] } | null
  viewer: { canRecord: boolean; canReassign: boolean; canReport: boolean }; cases: RunCase[]; sourceAttempt?: string | null; evidence: 'disabled' | 'status_receipt'
  scope: { id: string; code: string } | null }

// M09 defect reports. AI wording waits for D3 and evidence files for D4.
export const severities = ['critical', 'major', 'minor', 'trivial'] as const
export type Severity = typeof severities[number]
export type DefectState = 'draft' | 'confirmed' | 'withdrawn'
export type DefectLink = { id: string; code: string; state: DefectState }
export type DefectSummary = { id: string; code: string; state: DefectState; summary: string; severity: Severity | null
  priority: typeof priorities[number] | null; caseCode: string; step: number; runId: string; createdAt: string }
export type DefectInput = { summary: string; reproduction: string; expected: string; actual: string
  severity: Severity | null; priority: typeof priorities[number] | null }
export type Defect = DefectInput & { id: string; code: string; state: DefectState; author: RunPerson
  confirmedBy: RunPerson | null; confirmedAt: string | null; withdrawnBy: RunPerson | null; withdrawnAt: string | null
  createdAt: string
  source: { runId: string; runCode: string; runCaseId: string; caseId: string; caseCode: string; caseVersionId: string
    revision: number; stepId: string; step: number; stepResultId: string; attempt: number; status: StepStatus
    actual: string | null; recordedAt: string }
  missing: ('severity' | 'priority')[]; blockers: ('source_changed' | 'baseline_superseded')[]
  viewer: { canEdit: boolean; canConfirm: boolean; canWithdraw: boolean }; suggestions: 'disabled'; evidence: 'disabled' | 'verified' | 'unavailable' }

// M12 regression on the manual channel. A frozen scope never changes and never creates a pass.
export type RegressionCandidate = { caseId: string; caseCode: string; caseVersionId: string; revision: number; title: string
  requirementCode: string; changedOutcomes: number }
export type RegressionCandidates = { baseline: { id: string; sequence: number }; changedRequirements: number
  affected: (RegressionCandidate & { rank: number; reasons: ('requirement_added' | 'requirement_changed' | 'outcome_changed')[] })[]
  unaffected: RegressionCandidate[]; unresolved: { caseId: string; caseCode: string; requirementCode: string }[]
  viewer: { canSelect: boolean } }
export type RegressionObservation = { runId: string; runCode: string; caseVersionId: string; outcome: RunOutcome }
export type RegressionChange = 'unobserved' | 'new' | 'regressed' | 'fixed' | 'same' | 'changed'
export type RegressionScope = { id: string; code: string; rationale: string; scopeHash: string
  baseline: { id: string; sequence: number; current: boolean }; reviewer: RunPerson; createdAt: string
  items: { caseId: string; caseCode: string; caseVersionId: string; revision: number; title: string
    decision: 'included' | 'excluded'; basis: 'impact' | 'discretionary'; rank: number | null; reason: string | null }[]
  runs: { id: string; code: string; state: RunState; outcome: RunOutcome | null }[]
  comparison: { items: { caseId: string; current: RegressionObservation | null; previous: RegressionObservation | null
    change: RegressionChange }[]
    totals: Record<'included' | 'observed' | 'passed' | 'failed' | 'incomplete' | 'unobserved' | 'regressed' | 'fixed' | 'new', number> }
  viewer: { canRun: boolean } }
export type RegressionScopeSummary = { id: string; code: string; rationale: string; included: number; current: boolean; createdAt: string }

// M10 read-only readiness. No release policy (D5): no score, decision or passed gate.
export type ReadinessGate = { key: string; label: string; state: 'available' | 'stale' | 'unavailable'
  reason: 'derived' | 'baseline_superseded' | 'baseline_required' | 'no_completed_run' | 'no_scope' | 'no_observed_run' | 'decision_pending' | 'lab_unavailable'
  figures: Record<string, number>; sourceTime: string | null; link: string | null; decisions: string[] }
export type Readiness = { baseline: Trace['baseline']; baselines: Trace['baselines']
  policy: { id: null; state: 'not_approved'; decision: string }; score: null
  decision: { state: 'withheld'; reason: string }; gates: ReadinessGate[]
  blockers: { kind: string; count: number; link: string }[]; viewer: { canDecide: false; canOverride: false } }

// M16 protected previews. Private aggregate summaries only. No score is inferred.
export type ReportTemplate = 'test_summary' | 'defects' | 'coverage' | 'readiness'
export type ReportSection = { key: string; title: string; state: 'available' | 'stale' | 'unavailable'
  reason: 'derived' | 'baseline_superseded' | 'no_completed_run' | 'release_policy_required'
  figures: Record<string, number>; sourceTime: string | null; link: string | null; columns: string[]
  rows: { cells: string[]; link: string | null }[] }
export type ReportBaseline = { id: string; sequence: number; current: boolean }
export type ReportPreview = { id: string; code: string; template: ReportTemplate; title: string; contentHash: string
  createdAt: string; createdBy: { membershipId: string; displayName: string | null }; baseline: ReportBaseline
  freshness: 'current' | 'baseline_superseded'; canSaveLocal: boolean; score: null; sections: ReportSection[]
  distribution: { status: 'disabled'; reason: string; decision: string } }
export type ReportPreviewSummary = { id: string; code: string; template: ReportTemplate; title: string
  baseline: ReportBaseline; createdBy: string | null; createdAt: string }
