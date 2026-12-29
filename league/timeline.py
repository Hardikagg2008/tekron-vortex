"""Public fixture times use IST. Free text scores and undated times stay in Match Centre."""

import re
from datetime import date, datetime, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.utils import timezone as clock

IST = ZoneInfo("Asia/Kolkata")
DAYS = tuple(date(2027, 1, day) for day in (29, 30, 31))


def fixture_window(text):
    if not re.match(r"^\d{4}-\d{2}-\d{2}\s", text):
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}-\d{2}:\d{2}", text):
        raise ValueError
    day, times = text.split()
    start, end = (
        datetime.fromisoformat(day + "T" + t).replace(tzinfo=IST) for t in times.split("-")
    )
    if start.date() not in DAYS or end <= start:
        raise ValueError
    return start, end


def schedule_days(event):
    now = clock.now()
    days = {day: {"date": day, "matches": []} for day in DAYS}
    for row in event.fixture_rows:
        try:
            stage, match, text = row
            window = fixture_window(text)
        except ValueError:
            continue
        if window is None:
            continue
        start, end = window
        dates = "/".join(t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ") for t in window)
        params = urlencode(
            {"action": "TEMPLATE", "text": f"{event.name} · {stage} · {match}", "dates": dates}
        )
        days[start.date()]["matches"].append(
            {
                "stage": stage,
                "match": match,
                "start": start,
                "end": end,
                "calendar": "https://calendar.google.com/calendar/render?" + params,
                "status": "Upcoming" if now < start else "Scheduled now" if now < end else "Past",
            }
        )
    for day in days.values():
        day["matches"].sort(key=lambda item: item["start"])
    return list(days.values())
