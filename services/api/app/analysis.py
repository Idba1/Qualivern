"""Deterministic requirement analysis for M02 (method rules-v1).

No model is called. D3 has not approved any model route, so this analysis only
segments the authored text, reports wording it can locate exactly and asks
questions. It never invents a threshold, actor or behavior: every extracted
item is a verbatim span of the source text.
"""

from dataclasses import dataclass, field
from hashlib import sha256
import re

METHOD = "rules-v1"

# Sentence-level clauses. Spans index into the exact authored text.
_CLAUSE = re.compile(r"[^.;!?\n]+(?:[.;!?]+|$)", re.MULTILINE)
_STORY = re.compile(r"^\s*as an?\s+(?P<actor>[^,]+?)\s*,\s*I\s+(?:want|need|can)\s+(?:to\s+)?"
                    r"(?P<behavior>.+?)(?:\s*,?\s+so\s+that\s+.*)?[.;!?]*\s*$", re.IGNORECASE)
_MODAL = re.compile(r"^\s*(?:the\s+)?(?P<actor>[A-Za-z][\w\s-]{0,60}?)\s+"
                    r"(?P<modal>shall|must|should|will|can|may)\s+(?:not\s+)?(?P<behavior>.+?)[.;!?]*\s*$",
                    re.IGNORECASE)
_CONDITION = re.compile(r"\b(?:if|when|whenever|while|unless|after|before|once|given)\b[^,]*",
                        re.IGNORECASE)
_INPUT = re.compile(r"\b(?:enters?|inputs?|provides?|submits?|uploads?|selects?|types?|supplies?)\s+"
                    r"(?:an?\s+|the\s+|their\s+|his\s+|her\s+)?(?P<input>[\w\s-]{2,40}?)"
                    r"(?=\s+(?:and|or|to|into|in|on|for|with|then)\b|[,.;!?]|$)", re.IGNORECASE)
# Explicit numeric bounds become proposals only. A reviewer must confirm them (FR-M02.06).
_BOUND = re.compile(
    r"\b(?P<phrase>within|in under|under|at most|no more than|not more than|less than|fewer than|"
    r"up to|maximum of|at least|no less than|not less than|more than|greater than|minimum of)\s+"
    r"(?P<bound>\d+(?:\.\d+)?)\s*(?P<unit>%|[a-zA-Z]+)?", re.IGNORECASE)
_COMPARATOR = {
    "within": "<=", "in under": "<", "under": "<", "at most": "<=", "no more than": "<=",
    "not more than": "<=", "less than": "<", "fewer than": "<", "up to": "<=", "maximum of": "<=",
    "at least": ">=", "no less than": ">=", "not less than": ">=", "more than": ">",
    "greater than": ">", "minimum of": ">=",
}
# Terms that need a measurable limit or a definition before a check can be written.
_LIMIT_TERMS = ("fast", "quickly", "quick", "slow", "promptly", "immediately", "responsive",
                "real time", "real-time", "large", "small", "many", "few", "several", "high", "low",
                "short", "long", "reasonable", "timely", "as soon as possible", "frequently", "often",
                "minimal", "maximum", "minimum", "limited", "efficient", "scalable")
_VAGUE_TERMS = ("user-friendly", "user friendly", "easy", "simple", "intuitive", "appropriate",
                "adequate", "sufficient", "flexible", "robust", "seamless", "modern", "clean",
                "nice", "good", "normal", "normally", "usually", "etc", "and/or", "some",
                "approximately", "about", "as needed", "if possible", "where applicable", "secure")
_WEAK_MODALS = ("should", "may", "might", "could")
_MIN_WORDS = 4


def _terms(pattern_terms):
    alternation = "|".join(re.escape(term) for term in sorted(pattern_terms, key=len, reverse=True))
    return re.compile(rf"(?<![\w-])(?:{alternation})(?![\w-])", re.IGNORECASE)


_LIMIT = _terms(_LIMIT_TERMS)
_VAGUE = _terms(_VAGUE_TERMS)
_WEAK = _terms(_WEAK_MODALS)


@dataclass
class Clause:
    ordinal: int
    start: int
    end: int
    text: str
    mode: str = "informal"
    proposal: dict | None = None
    # "body" spans index the body. "criterion:N" spans index acceptance criterion N (1-based).
    source: str = "body"

    @property
    def text_hash(self):
        return sha256(self.text.encode()).hexdigest()

    def wire(self):
        return {"ordinal": self.ordinal, "source": self.source, "start": self.start, "end": self.end,
                "text": self.text, "mode": self.mode, "proposal": self.proposal}


@dataclass
class Question:
    clause: int
    kind: str
    term: str
    prompt: str
    required: bool

    @property
    def fingerprint(self):
        # Stable across revisions while the clause wording and the questioned term are unchanged.
        return sha256(f"{self.kind}\0{self.term.casefold()}\0{self.clause_text}".encode()).hexdigest()

    clause_text: str = ""


@dataclass
class Result:
    method: str = METHOD
    actors: list = field(default_factory=list)
    conditions: list = field(default_factory=list)
    inputs: list = field(default_factory=list)
    behaviors: list = field(default_factory=list)
    clauses: list = field(default_factory=list)
    questions: list = field(default_factory=list)
    insufficient: bool = False

    def content(self):
        return {"method": self.method, "actors": self.actors, "conditions": self.conditions,
                "inputs": self.inputs, "expectedBehavior": self.behaviors,
                "clauses": [clause.wire() for clause in self.clauses],
                "insufficientSource": self.insufficient}


def _add(items, value):
    value = " ".join(value.split()).strip(" ,.;!?")
    if value and value.casefold() not in (item.casefold() for item in items):
        items.append(value)


def clauses(text):
    found = []
    for match in _CLAUSE.finditer(text):
        raw = match.group(0)
        lead = len(raw) - len(raw.lstrip())
        stripped = raw.strip()
        if not re.search(r"\w", stripped):
            continue
        start = match.start() + lead
        found.append(Clause(len(found) + 1, start, start + len(stripped), stripped))
    return found


def analyze(body, criteria=()):
    """Analyze the body and each criterion. Criteria clauses follow body clauses."""
    result = Result()
    result.clauses = clauses(body)
    sources = [(clause, clause.text) for clause in result.clauses]
    criterion_clauses = []
    for number, wording in enumerate(criteria, 1):
        lead = len(wording) - len(wording.lstrip())
        stripped = wording.strip()
        clause = Clause(len(result.clauses) + number, lead, lead + len(stripped), stripped,
                        source=f"criterion:{number}")
        criterion_clauses.append(clause)
        sources.append((clause, clause.text))

    for clause, text in sources:
        story = _STORY.match(text)
        modal = _MODAL.match(text) if not story else None
        if story:
            _add(result.actors, story["actor"])
            _add(result.behaviors, story["behavior"])
        elif modal and not _CONDITION.match(text):
            _add(result.actors, modal["actor"])
            _add(result.behaviors, f'{modal["modal"].lower()} {modal["behavior"]}')
        for condition in _CONDITION.finditer(text):
            _add(result.conditions, condition.group(0))
        for item in _INPUT.finditer(text):
            _add(result.inputs, item["input"])

        bounds = list(_BOUND.finditer(text))
        if len(bounds) == 1:
            bound = bounds[0]
            phrase = bound["phrase"].lower()
            clause.mode = "formal_candidate"
            clause.proposal = {"comparator": _COMPARATOR[phrase], "bound": bound["bound"],
                               "unit": bound["unit"], "phrase": bound.group(0)}
            if not bound["unit"]:
                result.questions.append(Question(clause.ordinal, "unit", bound.group(0),
                                                 f'What unit applies to "{bound.group(0)}"?', True, text))
        elif len(bounds) > 1:
            result.questions.append(Question(
                clause.ordinal, "multiple_bounds", text,
                "This clause states several limits. Split it so each limit can be reviewed separately.",
                False, text))

        for term in {m.group(0).lower(): m.group(0) for m in _LIMIT.finditer(text)}.values():
            if not bounds:
                result.questions.append(Question(
                    clause.ordinal, "missing_limit", term,
                    f'"{term}" has no measurable limit. State the limit and its unit, or confirm '
                    "the clause is informal.", True, text))
        for term in {m.group(0).lower(): m.group(0) for m in _VAGUE.finditer(text)}.values():
            result.questions.append(Question(
                clause.ordinal, "vague_term", term,
                f'"{term}" is open to interpretation. Define it with an observable outcome.', True, text))
        if not story:
            for term in {m.group(0).lower(): m.group(0) for m in _WEAK.finditer(text)}.values():
                result.questions.append(Question(
                    clause.ordinal, "weak_modal", term,
                    f'"{term}" leaves the obligation unclear. Confirm whether it is mandatory.',
                    False, text))

    result.clauses += criterion_clauses
    words = len(re.findall(r"\w+", body))
    if words < _MIN_WORDS or not result.behaviors:
        result.insufficient = True
        result.questions.insert(0, Question(
            0, "insufficient_source", "",
            "The source does not describe an observable behavior. Add who does what and the "
            "expected outcome.", True, body.strip()))
    return result
