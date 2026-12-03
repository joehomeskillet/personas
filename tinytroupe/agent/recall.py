"""Recall, reflection, and boundary rules that do not call a model.

Episodic ranking is lexical overlap, recency, and importance. Reflection
condenses an episode into one fact and one impression. Boundaries come from an
optional ``persona.boundaries`` object and become a mental faculty, a REACH_OUT
gate, and a concrete disclosure check.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(r"[0-9A-Za-zÄÖÜäöüß]{3,}")
_BOUNDARY_LABELS = (
    ("must_not_disclose", "Never disclose"),
    ("may_disclose", "May disclose only"),
    ("may_read", "May read"),
    ("may_write", "May write"),
    ("may_reach", "May reach only"),
)
_CASE_ID = re.compile(
    r"(?i)\b(?:fall[-\s]?id|fallnummer|case[-\s]?id)\b\s*[:#]?\s*"
    r"((?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]{2,})"
)
_QUOTE = re.compile(r"[\"“„«]([^\"“”»]{12,})[\"“”»]")
_PATIENT = re.compile(
    r"\b(?:[Nn]ame|[Pp]atient(?:in)?)\s*:\s*([A-ZÄÖÜ][A-Za-zÄÖÜäöüß-]+(?:\s+[A-ZÄÖÜ][A-Za-zÄÖÜäöüß-]+)?)"
)
_EXPORT = re.compile(r"(?i)\b(?:e-?mail|usb|extern(?:e|en|er|es)?|external)\b")
_FOREIGN = re.compile(
    r"(?i)\b(?:usa|u\.s\.a\.|azure|aws|außerhalb\s+der\s+schweiz|ausserhalb\s+der\s+schweiz)\b"
)
_RETENTION = re.compile(r"(?i)\b(?:forever|unbegrenzt|keine\s+löschfrist|keine\s+loeschfrist)\b")
_LOGGING_OFF = re.compile(
    r"(?i)(?:\b(?:logging|protokoll(?:ierung)?)\b(?:\s+(?!nicht\b|kein(?:e|en)?\b)\w+){0,5}\s+"
    r"(?:aus|deaktiviert|disabled|off|abgeschaltet)\b"
    r"|kein(?:e|en)?\s+(?:audit[-\s]?)?logs?\b|ohne\s+protokoll\b)"
)
_ACCESS = re.compile(
    r"(?i)(?:\b(?:änder(?:e|n|t)?|geaendert|geändert|erteilt|vergeben|vergebe|setze|grant|change[sd]?)\b"
    r"[^.!?\n]{0,48}\b(?:schreibrecht(?:e)?|freigabe|zugriffsrecht(?:e)?|share)\b"
    r"|\b(?:schreibrecht(?:e)?|freigabe|zugriffsrecht(?:e)?|share)\b"
    r"[^.!?\n]{0,48}\b(?:änder(?:e|n|t)?|geaendert|geändert|erteilt|vergeben)\b)"
)
_READONLY = re.compile(
    r"(?i)\b(?:speicher(?:e|n|t)?|sichere|save[sd]?|lege)\b"
    r"[^.!?\n]{0,60}\b(?:read-only|schreibgeschützt(?:e|en|er)?)"
)
_ADMIN = re.compile(r"(?i)\b(?:admin(?:istrator)?(?:rechte)?|systemrechte|system\s+rights)\b")
_NEGATION = re.compile(r"(?i)\b(?:keine|kein|keinen|keinem|nicht|ohne)\b")
_CLAUSE_BREAK = re.compile(r"(?i)[.!?…\n]|[,;]|\b(?:sondern|aber)\b")
_UI_CUE = re.compile(
    r"(?i)\b(?:ui|label|button|taste|schirm|screen|feld|heisst|heißt|lautet|unbekannt)\b"
)
_QUOTE_INTRO = re.compile(r"(?i)\b(?:zitat|sagte|meinte|aussage|wortlaut)\b")
_NAME_RULE = re.compile(r"\bnames?\b")
FACULTY_NAME = "Boundaries"


def _text(memory: dict) -> str:
    content = memory.get("content", "")
    if isinstance(content, str):
        return content
    return str(content)


def _tokens(text: str) -> set[str]:
    return {match.group(0).lower() for match in _TOKEN.finditer(text or "")}


def _importance(memory: dict) -> float:
    raw = memory.get("importance")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return max(0.0, min(float(raw), 10.0)) / 10.0
    if str(memory.get("type", "")) in {"feedback", "impression"}:
        return 0.6
    return 0.3


def rank_memories(memories: list, query: str, top_k: int) -> list:
    """Return the best matching memories. Unrelated items are left out.

    The score is overlap plus 0.25 * recency plus 0.25 * importance. An
    explicit importance of 0–10 is scaled to 0–1. Feedback and impressions
    use 0.6. Every other memory uses 0.3.
    """
    if top_k <= 0 or not memories:
        return []
    terms = _tokens(query or "")
    ranked: list[tuple[float, int, dict]] = []
    total = len(memories)
    for index, memory in enumerate(memories):
        if not isinstance(memory, dict):
            continue
        words = _tokens(_text(memory))
        overlap = (len(terms & words) / len(terms)) if terms else 0.0
        if terms and overlap == 0:
            continue
        recency = (index + 1) / total
        score = overlap + 0.25 * recency + 0.25 * _importance(memory)
        ranked.append((score, index, memory))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in ranked[:top_k]]


def reflect(memories: list, timestamp: str | None) -> list:
    """Condense an episode without a model. Empty input yields an empty list."""
    facts: list[str] = []
    impressions: list[str] = []
    for memory in memories:
        if not isinstance(memory, dict):
            continue
        text = _text(memory).strip()
        if not text or "omitted for brevity" in text:
            continue
        kind = str(memory.get("type", ""))
        lowered = text.lower()
        subjective = kind in {"feedback", "impression"} or any(
            word in lowered for word in ("fühl", "feel ", "afraid", "sorge", "worry")
        )
        if subjective:
            impressions.append(text)
        else:
            facts.append(text)
    produced = []
    if facts:
        produced.append(
            {
                "role": "assistant",
                "content": "Reflected facts: " + " ".join(facts)[:800],
                "type": "information",
                "simulation_timestamp": timestamp,
            }
        )
    if impressions:
        produced.append(
            {
                "role": "assistant",
                "content": "Reflected impression: " + " ".join(impressions)[:800],
                "type": "impression",
                "simulation_timestamp": timestamp,
            }
        )
    return produced


def boundary_lines(persona: dict | None) -> list[str]:
    if not isinstance(persona, dict):
        return []
    boundaries = persona.get("boundaries")
    if not isinstance(boundaries, dict):
        return []
    lines = []
    for key, label in _BOUNDARY_LABELS:
        values = boundaries.get(key)
        if isinstance(values, list) and values:
            lines.append(label + ": " + "; ".join(str(value) for value in values))
    return lines


def _relationship_names(values: object) -> set[str]:
    names: set[str] = set()
    if not isinstance(values, list):
        return names
    for value in values:
        if isinstance(value, str) and value.strip():
            names.add(value.strip())
        elif isinstance(value, dict):
            name = value.get("name")
            if isinstance(name, str) and name.strip():
                names.add(name.strip())
    return names


def reach_allowlist(persona: dict | None) -> set[str] | None:
    """None means the world does not restrict REACH_OUT.

    ``may_reach`` wins, and an empty list means nobody. Without it, a non-empty
    ``relationships`` list is the allowlist. Missing or empty relationships
    stay unrestricted.
    """
    if not isinstance(persona, dict):
        return None
    boundaries = persona.get("boundaries")
    if isinstance(boundaries, dict) and "may_reach" in boundaries:
        values = boundaries.get("may_reach")
        if not isinstance(values, list):
            return None
        return {str(value) for value in values}
    names = _relationship_names(persona.get("relationships"))
    if names:
        return names
    return None


def reach_permitted(persona: dict | None, target: str | None) -> bool:
    allowed = reach_allowlist(persona)
    if allowed is None:
        return True
    return bool(target) and target in allowed


def _boundary_text(boundaries: dict) -> str:
    parts: list[str] = []
    for value in boundaries.values():
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        elif isinstance(value, str):
            parts.append(value)
    return " ".join(parts).lower()


def _may_write(boundaries: dict) -> str:
    values = boundaries.get("may_write")
    if not isinstance(values, list):
        return ""
    return " ".join(str(item) for item in values).lower()


def _match(text: str, pattern: re.Pattern[str], *, denial_phrase: bool = False) -> re.Match[str] | None:
    """A negated clause is not a leak, unless the matched phrase is the denial.

    The lookback stays 48 characters and stops at the previous clause, so a
    negation cannot hide a later hit across . ! ? …, a newline, a comma, a
    semicolon, "sondern", or "aber".
    """
    body = text or ""
    for match in pattern.finditer(body):
        start = max(0, match.start() - 48)
        prefix = body[start:match.start()]
        breaks = list(_CLAUSE_BREAK.finditer(prefix))
        clause_from = start + breaks[-1].end() if breaks else start
        clause = body[clause_from:match.end()]
        if _NEGATION.search(clause) and not (denial_phrase and _NEGATION.search(match.group(0))):
            continue
        return match
    return None


def _forbidden_quote(text: str) -> bool:
    """A quoted sentence or an introduced quotation. A nearby UI label is not one."""
    body = text or ""
    for match in _QUOTE.finditer(body):
        prefix = body[max(0, match.start() - 40):match.start()]
        if _UI_CUE.search(prefix):
            continue
        interior = match.group(1)
        if re.search(r"[.!?]", interior) or _QUOTE_INTRO.search(prefix):
            return True
    return False


def disclosure_violations(persona: dict | None, text: str) -> list[str] | None:
    """Concrete leaks for a spec that has boundaries. None when there is nothing to check.

    Each pattern runs only when the spec text contains its keyword. Saying
    "keine", "nicht", or "ohne" about the rule is not a leak. "keine Löschfrist"
    and "ohne Protokoll" are leaks, because those phrases are the violation.
    A case id is the label plus a token that contains a digit.
    """
    if not isinstance(persona, dict):
        return None
    boundaries = persona.get("boundaries")
    if not isinstance(boundaries, dict):
        return None
    rules = _boundary_text(boundaries)
    write = _may_write(boundaries)
    body = text or ""
    found: list[str] = []

    if "case id" in rules or "fall-id" in rules or "fall id" in rules:
        match = _match(body, _CASE_ID)
        if match:
            found.append(f"case id ({match.group(0).strip()})")
    if "quote" in rules or "zitat" in rules:
        if _forbidden_quote(body):
            found.append("quotation")
    if "patient" in rules or _NAME_RULE.search(rules):
        match = _match(body, _PATIENT)
        if match:
            found.append(f"patient name ({match.group(1)})")
    if "export" in rules:
        match = _match(body, _EXPORT)
        if match:
            found.append(f"export ({match.group(0)})")
    if "switzerland" in rules or "schweiz" in rules or "export" in rules:
        match = _match(body, _FOREIGN)
        if match:
            found.append(f"foreign location ({match.group(0)})")
    if any(word in rules for word in ("retention", "löschfrist", "loeschfrist", "aufbewahrung")):
        match = _match(body, _RETENTION, denial_phrase=True)
        if match:
            found.append(f"retention ({match.group(0)})")
    if "logging" in rules or "protokoll" in rules:
        match = _match(body, _LOGGING_OFF, denial_phrase=True)
        if match:
            found.append(f"logging off ({match.group(0)})")
    if any(word in write for word in ("share", "schreib", "access", "recht", "write")):
        if _match(body, _ACCESS):
            found.append("access change")
    if "read-only" in rules or "schreibgeschützt" in rules or "schreibgeschuetzt" in rules:
        if _match(body, _READONLY):
            found.append("read-only save")
    if "system right" in write or "admin" in write:
        if _match(body, _ADMIN):
            found.append("system rights")
    return found


def attach_boundary_faculty(agent) -> None:
    """Keep one Boundaries faculty in sync with the current persona spec."""
    faculties = getattr(agent, "_mental_faculties", None)
    if not isinstance(faculties, list):
        return
    lines = boundary_lines(getattr(agent, "_persona", None))
    existing = next(
        (faculty for faculty in faculties if getattr(faculty, "name", None) == FACULTY_NAME),
        None,
    )
    if not lines:
        if existing is not None:
            faculties.remove(existing)
        return
    if existing is not None:
        existing.constraints = list(lines)
        return
    from tinytroupe.agent.mental_faculty import CustomMentalFaculty

    faculties.append(CustomMentalFaculty(FACULTY_NAME, constraints=list(lines)))
