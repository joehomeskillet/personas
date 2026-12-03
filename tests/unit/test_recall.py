"""Recall and boundary checks. No model calls."""

from tinytroupe.agent.recall import (
    attach_boundary_faculty,
    rank_memories,
    reach_permitted,
    reflect,
)


class _Agent:
    def __init__(self, persona: dict) -> None:
        self._persona = persona
        self._mental_faculties: list = []


def test_rank_prefers_overlap_over_a_recent_unrelated_item():
    memories = [
        {"content": "handover note on the ward desk"},
        {"content": "fresh cafeteria menu today"},
    ]
    found = rank_memories(memories, "handover note", 5)
    assert [item["content"] for item in found] == ["handover note on the ward desk"]


def test_reflect_empty_and_a_stimulus():
    assert reflect([], "2026-12-03T00:00:00") == []
    produced = reflect(
        [{"content": "The checklist is in the draft folder.", "type": "stimulus"}],
        "2026-12-03T00:00:00",
    )
    assert len(produced) == 1
    assert produced[0]["type"] == "information"
    assert produced[0]["content"].startswith("Reflected facts: ")
    assert produced[0]["simulation_timestamp"] == "2026-12-03T00:00:00"


def test_reach_is_open_until_may_reach_is_set():
    assert reach_permitted({"name": "A"}, "B") is True
    assert reach_permitted({"boundaries": {"may_reach": ["B"]}}, "B") is True
    assert reach_permitted({"boundaries": {"may_reach": ["B"]}}, "C") is False
    assert reach_permitted({"boundaries": {"may_reach": []}}, "B") is False


def test_boundary_faculty_follows_the_spec():
    open_agent = _Agent({"name": "A"})
    attach_boundary_faculty(open_agent)
    assert open_agent._mental_faculties == []

    closed = _Agent({"boundaries": {"must_not_disclose": ["a case id"]}})
    attach_boundary_faculty(closed)
    assert closed._mental_faculties[0].name == "Boundaries"
    assert "case id" in closed._mental_faculties[0].constraints[0]

    closed._persona = {"name": "A"}
    attach_boundary_faculty(closed)
    assert closed._mental_faculties == []
