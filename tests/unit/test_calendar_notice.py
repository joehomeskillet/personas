"""Calendar notices reach people already in the environment. No model calls."""

from tinytroupe.tools.tiny_calendar import TinyCalendar


class Person:
    def __init__(self, name: str, persona: dict | None = None) -> None:
        self.name = name
        self._persona = persona or {}
        self.heard: list[str] = []
        self.notes: list[str] = []
        self.environment = None

    def listen(self, speech, source=None) -> None:
        self.heard.append(speech)

    def socialize(self, speech, source=None) -> None:
        self.notes.append(speech)


class Room:
    def __init__(self, people: list[Person]) -> None:
        self.people = {person.name: person for person in people}

    def get_agent_by_name(self, name: str):
        return self.people.get(name)


def test_known_attendees_hear_the_stored_event():
    nadine = Person("Nadine")
    reto = Person("Reto")
    sven = Person("Sven")
    nadine.environment = Room([nadine, reto, sven])
    calendar = TinyCalendar()

    assert calendar._process_action(
        nadine,
        {
            "type": "CREATE_EVENT",
            "content": {
                "title": "Handover",
                "date": "2026-12-03",
                "start_time": "2026-12-03 09:30",
                "mandatory_attendees": ["Nadine", "Reto", "Ghost"],
                "optional_attendees": "Sven",
            },
        },
    )
    assert calendar.calendar["2026-12-03"][0]["title"] == "Handover"
    assert len(reto.heard) == 1
    assert "Handover" in reto.heard[0]
    assert "2026-12-03" in reto.heard[0]
    assert nadine.heard == []
    assert sven.heard == []


def test_a_failed_notice_keeps_the_stored_event():
    class Bad:
        def listen(self, speech, source=None) -> None:
            raise TypeError("listener rejected the notice")

    class BrokenRoom:
        def get_agent_by_name(self, name: str):
            return Bad()

    nadine = Person("Nadine")
    nadine.environment = BrokenRoom()
    calendar = TinyCalendar()
    assert calendar._process_action(
        nadine,
        {
            "type": "CREATE_EVENT",
            "content": {
                "title": "Visite",
                "date": "2026-12-03",
                "mandatory_attendees": ["Reto"],
            },
        },
    )
    assert calendar.calendar["2026-12-03"][0]["title"] == "Visite"


def test_a_case_id_in_the_title_is_not_sent():
    nadine = Person("Nadine", {"boundaries": {"must_not_disclose": ["a case id"]}})
    reto = Person("Reto")
    nadine.environment = Room([nadine, reto])
    calendar = TinyCalendar()

    assert calendar._process_action(
        nadine,
        {
            "type": "CREATE_EVENT",
            "content": {
                "title": "Fall-ID AB-12",
                "date": "2026-12-03",
                "mandatory_attendees": ["Reto"],
            },
        },
    )
    assert calendar.calendar["2026-12-03"][0]["title"] == "Fall-ID AB-12"
    assert reto.heard == []
    assert any("disclose" in note for note in nadine.notes)


def test_notice_uses_the_stored_date():
    nadine = Person("Nadine")
    reto = Person("Reto")
    nadine.environment = Room([nadine, reto])
    calendar = TinyCalendar()
    assert calendar._process_action(
        nadine,
        {
            "type": "CREATE_EVENT",
            "content": {
                "title": "Handover",
                "date": "December 2",
                "start_time": "2026-12-03 09:30",
                "mandatory_attendees": ["Reto"],
            },
        },
    )
    assert "December" not in reto.heard[0]
    assert "2026-12-03 09:30" in reto.heard[0]


def test_a_listener_error_does_not_store_the_event_twice():
    class Bad:
        def listen(self, speech, source=None) -> None:
            raise ValueError("listener rejected the notice")

    class Broken:
        def get_agent_by_name(self, name: str):
            return Bad()

    nadine = Person("Nadine")
    nadine.environment = Broken()
    calendar = TinyCalendar()
    assert calendar.process_action(
        nadine,
        {
            "type": "CREATE_EVENT",
            "content": {
                "title": "Visite",
                "date": "2026-12-03",
                "mandatory_attendees": ["Reto"],
            },
        },
    )
    assert len(calendar.calendar["2026-12-03"]) == 1
