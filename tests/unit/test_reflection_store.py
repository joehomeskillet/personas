"""Offline reflection stays in episodic memory. No model calls and no embeddings."""

from tinytroupe.agent.tiny_person import TinyPerson


class _Memory:
    def __init__(self) -> None:
        self.stored: list[dict] = []
        self.committed = False

    def get_current_episode(self, item_types=None) -> list:
        return [{"content": "The checklist is in the draft folder.", "type": "stimulus"}]

    def store(self, item: dict) -> None:
        self.stored.append(item)

    def commit_episode(self) -> None:
        self.committed = True


def test_disabled_consolidation_stores_one_episode_reflection(monkeypatch) -> None:
    monkeypatch.setattr(
        "tinytroupe.agent.tiny_person.config_manager.get",
        lambda key, default=None: False,
    )
    memory = _Memory()

    class Stub:
        name = "Nadine"
        MIN_EPISODE_LENGTH = 5
        _current_episode_event_count = 99
        episodic_memory = memory
        _mental_state = {"datetime": "2026-12-03T00:00:00"}

    person = Stub()
    TinyPerson.consolidate_episode_memories(person)

    assert memory.committed is True
    assert len(memory.stored) == 1
    assert memory.stored[0]["content"].startswith("Reflected facts:")
    assert memory.stored[0]["simulation_timestamp"] == "2026-12-03T00:00:00"
    assert person._current_episode_event_count == 0


def test_a_reflected_fact_is_visible_in_the_episode_prompt() -> None:
    class Stub:
        def retrieve_recent_memories(self, max_content_length=None) -> list:
            return [
                {
                    "role": "assistant",
                    "content": "Reflected facts: The checklist is in the draft folder.",
                    "type": "information",
                    "simulation_timestamp": "2026-12-03T00:00:00",
                },
                {
                    "role": "assistant",
                    "content": {"action": {"type": "TALK", "content": "Das Menü ist da.", "target": "Reto"}},
                    "simulation_timestamp": "2026-12-03T00:00:00",
                },
            ]

    text = TinyPerson._render_recent_episodic_memories_for_prompt(Stub())
    assert "Reflected facts: The checklist is in the draft folder." in text
    assert "[ACTION:TALK]" in text
