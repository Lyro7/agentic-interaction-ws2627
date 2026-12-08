import json
import os
import sys
import time

from openai import OpenAI

from .tools import IRREVERSIBLE_TOOLS, TOOL_DEFINITIONS, TOOL_HANDLERS

MAX_STEPS = 5
SYSTEM_PROMPT = (
    "You are an assistant for calendar events, weather, and train connections. "
    "Use getCalendar for every requested calendar date, getWeather for weather "
    "questions and umbrella recommendations, and getTransit for train journeys. "
    "For combined questions, call every relevant tool before answering. "
    "Use createAppointment when the user asks to create an appointment. "
    "If an action is denied, do not retry it. Continue any remaining work "
    "and tell the user which action was not performed. "
    "Use lowercase city slugs such as ulm and muenchen (Munich). "
    "If no train origin is stated or implied, assume Ulm and clearly state this. "
    "For travel weather, use the destination unless another place is specified. "
    "Base all factual claims and recommendations on tool results. "
    "Never invent missing values. If data is unavailable, say so explicitly. "
    "If a lookup fails, identify the affected lookup and continue with any "
    "remaining results. "
    "Group the final answer by date and write in plain language. "
    "For calendar events, include the time, title, and location when available. "
    "If the events list is empty, say 'No events scheduled' for that date. "
    "Never output raw JSON.")

def request_approval(log, tool, args):
    log("approval_request", tool=tool, args=args)
    if os.environ.get("AUTO_APPROVE") == "1":
        approved = True
    else:
        print("Approve this action? [y/N] ", end="", file=sys.stderr, flush=True)
        try:
            approved = input().strip().casefold() in {"y", "yes", "j", "ja"}
        except EOFError:
            approved = False

    log(
        "approval_granted" if approved else "approval_denied",
        tool=tool,
        args=args,
        ok=approved)
    return approved

def describe_action(tool, args):
    if tool == "createAppointment":
        return (
            f'create appointment "{args["title"]}" on {args["date"]}, '
            f'{args["start"]}–{args["end"]}')
    return f"{tool} {args}"

def execute_tool(tool, args, *, condition, log):
    tool_start = time.perf_counter()
    action = None
    approved = True

    try:
        log("tool_call", tool=tool, args=args)
        handler = TOOL_HANDLERS.get(tool)
        if handler is None:
            raise ValueError(f"Unknown tool: {tool}")

        if tool in IRREVERSIBLE_TOOLS:
            action = describe_action(tool, args)
            if condition == "preview":
                print(f"Plan: {action}", file=sys.stderr)
                approved = request_approval(log, tool, args)

        if approved:
            result = handler(**args)
        else:
            result = {
                "status": "approval_denied",
                "message": "Action was not approved or executed.",
            }
    except Exception as error:
        if action is not None and condition == "direct":
            print(f"Action failed: {action} ({error})", file=sys.stderr)
        log(
            "tool_result",
            ok=False,
            tool=tool,
            args=args,
            duration_ms=(time.perf_counter() - tool_start) * 1000,
            error=str(error))
        return {"error": str(error)}

    if action is not None and condition == "direct":
        print(f"Completed: {action}", file=sys.stderr)
    log(
        "tool_result",
        ok=approved,
        tool=tool,
        args=args,
        duration_ms=(time.perf_counter() - tool_start) * 1000,
        result=result)
    return result

def run_task(question, model, log, call_tool):
    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"])
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    approval_denied = False
    answer = None
    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto")
        message = response.choices[0].message
        messages.append(message)
        if not message.tool_calls:
            answer = message.content
            break

        for call in message.tool_calls:
            tool = call.function.name
            tool_start = time.perf_counter()
            try:
                args = json.loads(call.function.arguments)
            except Exception as error:
                log(
                    "tool_result",
                    ok=False,
                    tool=tool,
                    duration_ms=(time.perf_counter() - tool_start) * 1000,
                    error=str(error))
                result = {"error": str(error)}
            else:
                result = call_tool(tool, args)

            if isinstance(result, dict) and result.get("status") == "approval_denied":
                approval_denied = True
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
    else:
        if not approval_denied:
            raise RuntimeError("Step limit reached.")

    if answer and answer.strip():
        return answer
    if approval_denied:
        return "An action was not approved and was not executed."
    raise RuntimeError("Model returned no final answer")
