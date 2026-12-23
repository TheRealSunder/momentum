from datetime import datetime

from core.day_manager import behavioral_date, in_evening_window
from core.settings import Settings
from core.storage import DayState


def simulate_event(
    event: str, local: datetime, settings: Settings, state: DayState | None = None
) -> str:
    day = behavioral_date(local, settings.reset)
    morning_complete = state is not None and state.day == day and state.morning_complete
    evening_complete = state is not None and state.day == day and state.evening_complete
    if event == "Login":
        return "Morning already complete." if morning_complete else "Morning checklist due."
    if event == "Shutdown request":
        if not in_evening_window(local, settings.evening_start, settings.reset):
            return "Outside the evening review window."
        return "Evening already reviewed." if evening_complete else "Evening review due."
    if event in ("Sleep", "Hibernate", "Resume", "Restart"):
        return "No checklist or review is due for this event."
    raise ValueError(f"Unknown simulated event: {event}")
