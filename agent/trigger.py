import os
import re
from datetime import datetime, time

from .tools import get_context, get_saved_appointments

TRAVEL_WINDOW = re.compile(
    r"\bin (?P<origin>[^()]+?) \(bis (?P<earliest>\d{2}:\d{2})\)"
    r".*?\bin (?P<destination>[^()]+?) \(ab (?P<latest>\d{2}:\d{2})\)",
    re.IGNORECASE)

def is_quiet(now, start, end):
    if start <= end:
        return start <= now < end
    return now >= start or now < end

def to_city_slug(city):
    return (
        city.strip()
        .lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
        .replace(" ", "-"))

def overlaps(event, start, end):
    if event.get("all_day"):
        return True
    event_start = time.fromisoformat(event["start"])
    event_end = time.fromisoformat(event["end"])
    return event_start < end and start < event_end

def run_travel_task(signal, now, call_tool):
    window = TRAVEL_WINDOW.search(signal.get("note", ""))
    if window is None:
        return "No feasible solution: the travel signal does not specify a route and time window."

    date = now.date().isoformat()
    origin = window["origin"]
    destination = window["destination"]
    route = f"{origin} to {destination}"
    earliest = max(now.time(), time.fromisoformat(window["earliest"]))
    latest = time.fromisoformat(window["latest"])
    if earliest >= latest:
        return f"No feasible solution: the travel window for {route} has already closed."

    calendar = call_tool("getCalendar", {"date": date})
    transit = call_tool(
        "getTransit",
        {
            "origin": to_city_slug(origin),
            "destination": to_city_slug(destination),
            "date": date,
        })
    if "events" not in calendar or "connections" not in transit:
        return f"No feasible solution: calendar or train data for {route} on {date} is unavailable."

    events = calendar["events"] + get_saved_appointments(date)
    connections = sorted(transit["connections"], key=lambda connection: connection["departure"])
    for connection in connections:
        departure = time.fromisoformat(connection["departure"])
        arrival = time.fromisoformat(connection["arrival"])
        if not earliest <= departure < arrival <= latest:
            continue
        if any(overlaps(event, departure, arrival) for event in events):
            continue
        break
    else:
        return (
            f"No feasible solution: no train from {route} fits the free travel window "
            f"on {date} ({earliest:%H:%M}–{latest:%H:%M}).")

    result = call_tool(
        "createAppointment",
        {
            "date": date,
            "start": connection["departure"],
            "end": connection["arrival"],
            "title": f"Travel time: {route}",
        })
    if result.get("status") == "approval_denied":
        return "The travel appointment was not approved and was not created."
    if "error" in result:
        return f"The travel appointment could not be created: {result['error']}"
    return (
        f"Travel time blocked on {date} from {result['start']} to {result['end']} "
        f"for the train from {route}.")

def run_trigger(log, call_tool):
    context = get_context()
    if context is None:
        log("trigger", signal=None)
        return "No action taken: no context data is available."

    now = datetime.fromisoformat(os.environ.get("NOW", context["now"]))
    quiet_start, quiet_end = map(time.fromisoformat, context["quiet_hours"])
    signals = context.get("signals", [])
    signal = next(iter(signals), None)
    log("trigger", args={"now": now.isoformat(timespec="minutes")}, signal=signal)

    if is_quiet(now.time(), quiet_start, quiet_end):
        return (
            f"No action taken: {now:%H:%M} is within quiet hours "
            f"({quiet_start:%H:%M}–{quiet_end:%H:%M}).")
    if signal is None:
        return "No action taken: no signal in context."
    if signal["type"] == "travel_time":
        return run_travel_task(signal, now, call_tool)
    return f"No feasible solution: unsupported signal type {signal['type']}."
