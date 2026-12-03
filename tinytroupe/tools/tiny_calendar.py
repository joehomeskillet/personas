import json
import re
import textwrap

from tinytroupe.tools import logger, TinyTool
import tinytroupe.utils as utils

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CLOCK = re.compile(r"(\d{2}):(\d{2})")
_EVENT_KEYS = [
    "title",
    "description",
    "mandatory_attendees",
    "optional_attendees",
    "start_time",
    "end_time",
    "date",
]


class TinyCalendar(TinyTool):

    def __init__(self, owner=None):
        super().__init__(
            "calendar",
            "A basic calendar tool that allows agents to keep track meetings and appointments.",
            owner=owner,
            real_world_side_effects=False,
        )
        # date -> events. Each event has title, description, owner, attendees, and times.
        self.calendar: dict[str, list] = {}

    def add_event(
        self,
        date=None,
        title=None,
        description=None,
        owner=None,
        mandatory_attendees=None,
        optional_attendees=None,
        start_time=None,
        end_time=None,
    ) -> None:
        """Store one event. A CREATE_EVENT dict is accepted as ``date``."""
        if isinstance(date, dict):
            payload = date
            date = payload.get("date")
            title = payload.get("title", title)
            description = payload.get("description", description)
            owner = payload.get("owner", owner)
            mandatory_attendees = payload.get("mandatory_attendees", mandatory_attendees)
            optional_attendees = payload.get("optional_attendees", optional_attendees)
            start_time = payload.get("start_time", start_time)
            end_time = payload.get("end_time", end_time)
        if not isinstance(title, str) or not title.strip():
            raise ValueError("A calendar event needs a title.")
        if not isinstance(date, str) or _DATE.fullmatch(date) is None:
            if isinstance(start_time, str) and _DATE.fullmatch(start_time[:10] or ""):
                date = start_time[:10]
            else:
                raise ValueError("A calendar event needs a YYYY-MM-DD date.")
        self.calendar.setdefault(date, []).append(
            {
                "title": title.strip(),
                "description": description,
                "owner": owner,
                "mandatory_attendees": mandatory_attendees,
                "optional_attendees": optional_attendees,
                "start_time": start_time,
                "end_time": end_time,
            }
        )

    def find_events(self, year, month, day, hour=None, minute=None) -> list:
        """Events on that day. An hour or minute drops events with no start time."""
        key = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
        events = list(self.calendar.get(key, []))
        if hour is None and minute is None:
            return events
        found = []
        for event in events:
            match = _CLOCK.search(str(event.get("start_time") or ""))
            if match is None:
                continue
            if hour is not None and int(match.group(1)) != int(hour):
                continue
            if minute is not None and int(match.group(2)) != int(minute):
                continue
            found.append(event)
        return found

    def _process_action(self, agent, action: dict) -> bool:
        if not isinstance(action, dict) or action.get("type") != "CREATE_EVENT":
            return False
        content = action.get("content")
        if content is None:
            return False
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except json.JSONDecodeError:
                logger.debug("CREATE_EVENT content is not JSON.")
                return False
        if not isinstance(content, dict):
            return False
        try:
            utils.check_valid_fields(content, _EVENT_KEYS)
            self.add_event(content)
        except ValueError:
            return False
        return True

    def actions_definitions_prompt(self) -> str:
        prompt = """
              - CREATE_EVENT: You can create a new event in your calendar. The content of the event has many fields, and you should use a JSON format to specify them. Here are the possible fields:
                * title: The title of the event. Mandatory.
                * description: A brief description of the event. Optional.
                * mandatory_attendees: A list of agent names who must attend the event. Optional.
                * optional_attendees: A list of agent names who are invited to the event, but are not required to attend. Optional.
                * date: The day of the event, YYYY-MM-DD. Optional when start_time begins with that date.
                * start_time: The start, YYYY-MM-DD HH:MM. Optional.
                * end_time: The end, YYYY-MM-DD HH:MM. Optional.
            """
        # Attendees are stored and not notified. Notification needs a calendar on each agent.
        return utils.dedent(prompt)

    def actions_constraints_prompt(self) -> str:
        prompt = """
            - The title is mandatory.
            - Give date as YYYY-MM-DD, or start_time as YYYY-MM-DD HH:MM.
            - Do not put a patient name or a case id in the title or the description.
        """
        return textwrap.dedent(prompt)
