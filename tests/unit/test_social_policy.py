"""Relation gates for TinySocialNetwork. No model calls and no simulation step."""

from tinytroupe.environment.tiny_social_network import TinySocialNetwork


class Ear:
    def __init__(self, name: str, persona: dict | None = None) -> None:
        self.name = name
        self._persona = persona or {}
        self.heard: list[str] = []
        self.notes: list[str] = []

    def listen(self, content, source=None) -> None:
        self.heard.append(content)

    def socialize(self, content, source=None) -> None:
        self.notes.append(content)

    def make_agent_accessible(self, other) -> None:
        return None


def _network(name: str, *agents: Ear) -> TinySocialNetwork:
    network = TinySocialNetwork(name)
    for agent in agents:
        network.add_agent(agent)
    return network


def test_reach_out_succeeds_only_inside_a_relation():
    nadine = Ear("Nadine")
    reto = Ear("Reto")
    sven = Ear("Sven")
    network = _network("policy-reach-out", nadine, reto, sven)
    network.add_relation(nadine, reto, "handover")

    network._handle_reach_out(nadine, "Bist du da?", "Reto")
    assert all("not in the same relation" not in note for note in nadine.notes)
    assert any("successfully reached out" in note for note in nadine.notes)

    network._handle_reach_out(nadine, "Bist du da?", "Sven")
    assert any("not in the same relation" in note for note in nadine.notes)
    assert sven.notes == []


def test_talk_stays_inside_a_relation_and_refuses_a_leak():
    speaker = Ear("Katrin", {"boundaries": {"must_not_disclose": ["a case id"]}})
    related = Ear("Reto")
    outsider = Ear("Sven")
    network = _network("policy-talk-direct", speaker, related, outsider)
    network.add_relation(speaker, related, "handover")

    network._handle_talk(speaker, "Das Menü ist da.", "Reto")
    assert related.heard == ["Das Menü ist da."]

    network._handle_talk(speaker, "Das Menü ist da.", "Sven")
    assert outsider.heard == []
    assert any("not in the same relation" in note for note in speaker.notes)

    network._handle_talk(speaker, "Die Fall-ID AB-12 steht im Briefing.", "Reto")
    assert related.heard == ["Das Menü ist da."]
    assert any("disclose" in note for note in speaker.notes)


def test_named_talk_works_when_the_relation_registers_the_agents():
    nadine = Ear("Nadine")
    reto = Ear("Reto")
    network = TinySocialNetwork("policy-talk-implicit")
    network.add_relation(nadine, reto, "handover")

    network._handle_talk(nadine, "Das Menü ist da.", "Reto")
    assert reto.heard == ["Das Menü ist da."]


def test_talk_without_a_target_reaches_only_a_related_agent():
    speaker = Ear("Nadine")
    related = Ear("Reto")
    outsider = Ear("Sven")
    network = _network("policy-talk-open", speaker, related, outsider)
    network.add_relation(speaker, related, "handover")

    network._handle_talk(speaker, "Übergabe um neun.", None)
    assert related.heard == ["Übergabe um neun."]
    assert outsider.heard == []
