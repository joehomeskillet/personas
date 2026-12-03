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
    ) -> dict:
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
        event = {
            "title": title.strip(),
            "description": description,
            "owner": owner,
            "mandatory_attendees": mandatory_attendees,
            "optional_attendees": optional_attendees,
            "start_time": start_time,
            "end_time": end_time,
            "date": date,
        }
        self.calendar.setdefault(date, []).append(event)
        return event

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
            event = self.add_event(content)
        except ValueError:
            return False
        # The event stays stored even when a notice cannot be delivered.
        self._notify_attendees(agent, event)
        return True

    def _notify_attendees(self, agent: object, event: dict) -> None:
        """Tell attendees who are already in the owner's environment."""
        if agent is None:
            return
        environment = getattr(agent, "environment", None)
        lookup = getattr(environment, "get_agent_by_name", None)
        if not callable(lookup):
            return
        owner_name = getattr(agent, "name", None)
        names: list[str] = []
        seen: set[str] = set()
        for key in ("mandatory_attendees", "optional_attendees"):
            values = event.get(key)
            if not isinstance(values, list):
                continue
            for value in values:
                if not isinstance(value, str) or not value.strip():
                    continue
                name = value.strip()
                if name == owner_name or name in seen:
                    continue
                seen.add(name)
                names.append(name)
        title = event.get("title") if isinstance(event.get("title"), str) else ""
        date = event.get("date") if isinstance(event.get("date"), str) else ""
        start = event.get("start_time") if isinstance(event.get("start_time"), str) else ""
        start = start.strip()
        when = start if date and start.startswith(date) else " ".join(part for part in (date, start) if part)
        notice = f"Calendar: {title} on {when}."
        from tinytroupe.agent.recall import disclosure_violations

        violations = disclosure_violations(getattr(agent, "_persona", None), notice)
        if violations:
            self._tell(
                agent,
                "socialize",
                "You cannot say that here. It would disclose: " + "; ".join(violations) + ".",
            )
            return
        for name in names:
            other = None
            try:
                other = lookup(name)
            except (AttributeError, TypeError, ValueError):
                continue
            self._tell(other, "listen", notice, source=agent)

    def _tell(self, agent: object, method: str, text: str, source: object = None) -> None:
        """One failed notice must not retry the stored event."""
        action = getattr(agent, method, None)
        if not callable(action):
            return
        try:
            action(text, source=source if source is not None else agent)
        except Exception:
            logger.warning("Calendar %s was not delivered.", method)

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
        return utils.dedent(prompt)

    def actions_constraints_prompt(self) -> str:
        prompt = """
            - The title is mandatory.
            - Give date as YYYY-MM-DD, or start_time as YYYY-MM-DD HH:MM.
            - Do not put a patient name or a case id in the title or the description.
        """
        return textwrap.dedent(prompt)
