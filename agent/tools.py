import json
import os
from pathlib import Path
from urllib.parse import quote

import requests

CALENDAR_FILE = Path(__file__).resolve().parent.parent / "var" / "calendar.jsonl"
IRREVERSIBLE_TOOLS = frozenset({"createAppointment"})

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "createAppointment",
            "description": "Create a calendar appointment.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format."},
                    "start": {"type": "string", "description": "Start time in HH:MM format."},
                    "end": {"type": "string", "description": "End time in HH:MM format."},
                    "title": {"type": "string", "description": "Appointment title."},
                },
                "required": ["date", "start", "end", "title"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "getCalendar",
            "description": "Get calendar events for a given date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Calendar date in YYYY-MM-DD format.",
                    },
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "getWeather",
            "description": "Get the weather forecast for a city and date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City slug, e.g. ulm or muenchen (Munich).",
                    },
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format."},
                },
                "required": ["city", "date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "getTransit",
            "description": "Get train connections between two cities on a given date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Departure city slug, e.g. ulm."},
                    "destination": {
                        "type": "string",
                        "description": "Arrival city slug, e.g. muenchen (Munich).",
                    },
                    "date": {
                        "type": "string",
                        "description": "Departure date in YYYY-MM-DD format.",
                    },
                },
                "required": ["origin", "destination", "date"],
            },
        },
    },
]

def read_mock_data(path: str, *, missing=None):
    base_url = os.environ["DATA_BASE_URL"].rstrip("/")
    response = requests.get(f"{base_url}/{path}", timeout=10)
    if response.status_code == 404:
        return missing
    response.raise_for_status()
    return response.json()

def get_context():
    return read_mock_data("context.json")

def get_calendar(date: str):
    return read_mock_data(
        f"calendar/{date}.json",
        missing={"message": f"No calendar data available for {date}."})

def get_weather(city: str, date: str):
    return read_mock_data(
        f"weather/{quote(city, safe='')}/{quote(date, safe='')}.json",
        missing={"message": f"No weather data available for {city} on {date}."})

def get_transit(origin: str, destination: str, date: str):
    route = f"{quote(origin, safe='')}/{quote(destination, safe='')}"
    return read_mock_data(
        f"transit/{route}/{quote(date, safe='')}.json",
        missing={"message": f"No train data available from {origin} to {destination} on {date}."})

def get_saved_appointments(date: str):
    try:
        with CALENDAR_FILE.open(encoding="utf-8") as file:
            appointments = [json.loads(line) for line in file if line.strip()]
    except FileNotFoundError:
        return []
    return [appointment for appointment in appointments if appointment["date"] == date]

def create_appointment(date: str, start: str, end: str, title: str):
    appointment = {"date": date, "start": start, "end": end, "title": title}
    CALENDAR_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CALENDAR_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(appointment, ensure_ascii=False) + "\n")
    return appointment

TOOL_HANDLERS = {
    "createAppointment": create_appointment,
    "getCalendar": get_calendar,
    "getWeather": get_weather,
    "getTransit": get_transit,
}
