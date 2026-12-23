from datetime import date, datetime, time, timedelta


def behavioral_date(local: datetime, reset: time = time(4)) -> date:
    if local.time() < reset:
        return local.date() - timedelta(days=1)
    return local.date()


def in_evening_window(
    local: datetime, start: time = time(20), reset: time = time(4)
) -> bool:
    return local.time() >= start or local.time() < reset
