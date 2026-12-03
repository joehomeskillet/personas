"""TinyCalendar stores and finds events. No model calls."""

from tinytroupe.tools.tiny_calendar import TinyCalendar


def test_create_event_stores_and_finds_by_day_and_hour():
    calendar = TinyCalendar()
    assert calendar._process_action(
        None,
        {
            "type": "CREATE_EVENT",
            "content": '{"title": "Handover", "start_time": "2026-12-03 09:30", "end_time": "2026-12-03 09:45"}',
        },
    )
    assert calendar._process_action(
        None,
        {"type": "CREATE_EVENT", "content": {"title": "Lunch", "date": "2026-12-03"}},
    )
    day = calendar.find_events(2026, 12, 3)
    assert [item["title"] for item in day] == ["Handover", "Lunch"]
    assert [item["title"] for item in calendar.find_events(2026, 12, 3, hour=9)] == ["Handover"]
    assert calendar.find_events(2026, 12, 4) == []


def test_create_event_rejects_bad_content():
    calendar = TinyCalendar()
    assert calendar._process_action(None, {"type": "CREATE_EVENT", "content": "not json"}) is False
    assert calendar._process_action(None, {"type": "CREATE_EVENT", "content": ["title"]}) is False
    assert calendar._process_action(None, {"type": "CREATE_EVENT", "content": {"description": "x"}}) is False
    assert calendar._process_action(None, {"type": "CREATE_EVENT", "content": {"title": "x", "patient": "A"}}) is False
    assert calendar.calendar == {}
    calendar.add_event("2026-12-03", "Visite")
    assert calendar.calendar["2026-12-03"][0]["title"] == "Visite"


def test_constraint_prompt_forbids_a_patient_name():
    prompt = TinyCalendar().actions_constraints_prompt()
    assert "title" in prompt.lower()
    assert "YYYY-MM-DD" in prompt
    assert "case id" in prompt
