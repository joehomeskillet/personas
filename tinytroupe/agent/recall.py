"""Recall, reflection, and boundary rules that do not call a model.

Episodic ranking is lexical overlap plus recency. Reflection condenses an
episode into one fact and one impression. Boundaries come from an optional
``persona.boundaries`` object and become a mental faculty plus a REACH_OUT gate.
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
FACULTY_NAME = "Boundaries"


def _text(memory: dict) -> str:
    content = memory.get("content", "")
    if isinstance(content, str):
        return content
    return str(content)


def _tokens(text: str) -> set[str]:
    return {match.group(0).lower() for match in _TOKEN.finditer(text or "")}


def rank_memories(memories: list, query: str, top_k: int) -> list:
    """Return the best matching memories. Unrelated items are left out."""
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
        ranked.append((overlap + 0.35 * recency, index, memory))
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


def reach_allowlist(persona: dict | None) -> set[str] | None:
    """None means the world does not restrict REACH_OUT."""
    if not isinstance(persona, dict):
        return None
    boundaries = persona.get("boundaries")
    if not isinstance(boundaries, dict) or "may_reach" not in boundaries:
        return None
    values = boundaries.get("may_reach")
    if not isinstance(values, list):
        return None
    return {str(value) for value in values}


def reach_permitted(persona: dict | None, target: str | None) -> bool:
    allowed = reach_allowlist(persona)
    if allowed is None:
        return True
    return bool(target) and target in allowed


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
