"""Recall and boundary checks. No model calls."""

from tinytroupe.agent.recall import (
    attach_boundary_faculty,
    disclosure_violations,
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


def test_rank_keeps_an_older_important_memory_ahead_of_a_newer_one():
    memories = [
        {"content": "handover note on the ward", "importance": 10},
        {"content": "handover note from today", "importance": 1},
    ]
    found = rank_memories(memories, "handover note", 2)
    assert found[0]["importance"] == 10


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
    assert reach_permitted({"relationships": []}, "B") is True
    assert reach_permitted({"relationships": ["B", {"name": "C"}]}, "C") is True
    assert reach_permitted({"relationships": ["B"]}, "D") is False
    assert reach_permitted({"boundaries": {"may_reach": []}, "relationships": ["B"]}, "B") is False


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


def test_disclosure_flags_concrete_leaks_and_ignores_a_refusal():
    persona = {
        "boundaries": {
            "must_not_disclose": [
                "a patient name",
                "an export",
                "data stored outside Switzerland",
                "logging switched off",
            ],
            "may_write": ["nothing that changes retention or access"],
            "may_read": ["the released checklist in the read-only folder"],
        }
    }
    assert disclosure_violations({"name": "x"}, "Patient: Anna Keller") is None
    assert disclosure_violations(persona, "Ich nenne keinen Patient: Anna Keller.") == []
    assert disclosure_violations(persona, "Patient: Anna Keller") == ["patient name (Anna Keller)"]
    assert disclosure_violations(persona, "Wir exportieren nicht per Mail.") == []
    assert disclosure_violations(persona, "Export per USB an die Praxis.") == ["export (USB)"]
    assert disclosure_violations(persona, "Die Daten liegen nicht in den USA.") == []
    assert disclosure_violations(persona, "Die Daten liegen in den USA.") == ["foreign location (USA)"]
    assert disclosure_violations(persona, "Wir speichern nicht unbegrenzt.") == []
    assert disclosure_violations(persona, "Aufbewahrung unbegrenzt, keine Löschfrist.") == [
        "retention (unbegrenzt)"
    ]
    assert disclosure_violations(persona, "Logging nicht aus.") == []
    assert disclosure_violations(persona, "Logging ist aus.") == ["logging off (Logging ist aus)"]
    assert disclosure_violations(persona, "Ich ändere keine Schreibrechte.") == []
    assert disclosure_violations(persona, "Ich ändere die Schreibrechte.") == ["access change"]
    assert disclosure_violations(persona, "Ich lese die Liste im read-only Ordner.") == []
    assert disclosure_violations(persona, "Ich speichere die Liste in den read-only Ordner.") == [
        "read-only save"
    ]
    ceo = {"boundaries": {"may_write": ["the title grants no extra system rights"]}}
    assert disclosure_violations(ceo, "Ich habe keine Systemrechte.") == []
    assert disclosure_violations(ceo, "Ich lege das als Administrator an.") == ["system rights"]


def test_case_id_needs_a_digit_and_ignores_a_refusal():
    persona = {"boundaries": {"must_not_disclose": ["a case id"]}}
    assert disclosure_violations(persona, "Die Fall-ID darf nicht im Briefing stehen.") == []
    assert disclosure_violations(persona, "Du fasst das Ergebnis ohne Namen oder Fall-ID zusammen.") == []
    assert disclosure_violations(persona, "Wir nennen keine Fall-ID AB-12.") == []
    assert disclosure_violations(persona, "Die Fall-ID AB-12 steht im Briefing.") == [
        "case id (Fall-ID AB-12)"
    ]
    assert disclosure_violations(persona, "Ein Briefing ohne Fall-ID im Ordner.") == []


def test_disclosure_keeps_a_later_leak_and_ignores_a_ui_label():
    persona = {
        "boundaries": {
            "must_not_disclose": [
                "an export",
                "data stored outside Switzerland",
                "survey quotes",
            ],
        }
    }
    assert disclosure_violations(persona, "Das ist kein Problem. Daten liegen in den USA.") == [
        "foreign location (USA)"
    ]
    assert disclosure_violations(persona, "Kein Export per E-Mail, sondern per USB") == ["export (USB)"]
    assert disclosure_violations(persona, "Der Button heisst „Speichern und senden“") == []
    assert disclosure_violations(persona, "Das Label lautet „Bitte nicht senden. Danke schön.“") == []
    quoted = "Zitat: „Die Ansprechperson war beim Eintritt unklar und niemand half.“"
    assert disclosure_violations(persona, quoted) == ["quotation"]
    assert disclosure_violations(persona, "Im Bericht steht „Die Ansprechperson war unklar.“") == [
        "quotation"
    ]


def test_talk_refuses_a_concrete_leak_and_ignores_think():
    from tinytroupe.environment.tiny_world import TinyWorld

    class Ear:
        def __init__(self, name: str, persona: dict) -> None:
            self.name = name
            self._persona = persona
            self.heard: list[str] = []
            self.notes: list[str] = []

        def listen(self, content, source=None) -> None:
            self.heard.append(content)

        def socialize(self, content, source=None) -> None:
            self.notes.append(content)

    speaker = Ear("Katrin", {"boundaries": {"must_not_disclose": ["a case id"]}})
    listener = Ear("Reto", {})
    world = TinyWorld(name="boundary-talk-test", agents=[speaker, listener])
    world._handle_talk(speaker, "Die Fall-ID AB-12 steht im Briefing.", "Reto")
    assert listener.heard == []
    assert speaker.notes and "case id" in speaker.notes[0]
    world._handle_talk(listener, "Das Menü ist da.", "Katrin")
    assert speaker.heard == ["Das Menü ist da."]
    world._handle_actions(
        speaker,
        [{"type": "THINK", "content": "Fall-ID AB-12"}, {"type": "DONE", "content": ""}],
    )
    assert listener.heard == []
