import os
import sys
import json
import uuid
import time

from pathlib import Path
from datetime import datetime, timezone
from functools import partial
from dotenv import load_dotenv
from openai import OpenAI

from .tools import IRREVERSIBLE_TOOLS, tool_handlers, tools

MAX_STEPS = 5

def writeLog(log_file, run_id, event, model, ok=True,
             tool=None, args=None, duration_ms=0, *, condition, **extra):

    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "event": event,
        "condition": condition,
        "tool": tool,
        "args": args,
        "ok": ok,
        "model": model,
        "duration_ms": round(duration_ms, 2),
        **extra
    }

    with open(log_file, "a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")

def request_approval(log, model, tool, args):
    log("approval_request", model, tool=tool, args=args)
    if os.environ.get("AUTO_APPROVE") == "1":
        approved = True
    else:
        print("Approve this action? [y/N] ", end="", file=sys.stderr, flush=True)
        try:
            approved = input().strip().casefold() in {"y", "yes", "j", "ja"}
        except EOFError:
            approved = False

    log("approval_granted" if approved else "approval_denied", model,
        tool=tool, args=args, ok=approved)
    return approved

def describe_action(tool, args):
    if tool == "createAppointment":
        return f'create appointment "{args["title"]}" on {args["date"]}, {args["start"]}–{args["end"]}'
    return f"{tool} {args}"

def main():
    question = " ".join(sys.argv[1:])

    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    condition = os.environ.get("CONDITION")
    if condition not in {"preview", "direct"}:
        print("Error: Set CONDITION to preview or direct.", file=sys.stderr)
        sys.exit(1)
    
    model = None

    run_id = str(uuid.uuid4())

    log_dir = Path(__file__).resolve().parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / f"{run_id}.jsonl"
    log = partial(writeLog, log_file, run_id, condition=condition)
    run_start = time.perf_counter()

    try:
        model = os.environ["MODEL"]

        log(
            "user_task", model,
            args={"question": question}
        )

        if not question.strip():
            raise ValueError("No question provided.")

        client = OpenAI(
            api_key =os.environ["OPENAI_API_KEY"],
            base_url=os.environ["OPENAI_BASE_URL"]
        )

        messages = [
            {
            "role": "system",
            "content": (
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
                "Never output raw JSON."
            )
            },
            {"role": "user", "content": question}
        ]
        
        approval_denied = False
        for step in range(MAX_STEPS):

            response = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=tools,
                tool_choice="auto"
            )

            message = response.choices[0].message
            messages.append(message)

            if not message.tool_calls:
                answer = message.content
                break
            
            for call in message.tool_calls:
                args = None
                tool = call.function.name
                action = None
                tool_start = time.perf_counter()

                try:
                    args = json.loads(call.function.arguments)

                    log(
                        "tool_call", model,
                        tool=tool,
                        args=args
                    )

                    handler = tool_handlers.get(tool)
                    if handler is None:
                        raise ValueError(f"Unknown tool: {tool}")

                    approved = True
                    if tool in IRREVERSIBLE_TOOLS:
                        action = describe_action(tool, args)
                        if condition == "preview":
                            print(f"Plan: {action}", file=sys.stderr)
                            approved = request_approval(log, model, tool, args)

                    if approved:
                        result = handler(**args)
                    else:
                        approval_denied = True
                        result = {
                            "status": "approval_denied",
                            "message": "Action was not approved or executed.",
                        }

                except Exception as error:
                    result = {"error": str(error)}
                    if action is not None and condition == "direct":
                        print(f"Action failed: {action} ({error})", file=sys.stderr)
                    log(
                        "tool_result", model,
                        ok=False,
                        tool=tool,
                        args=args,
                        duration_ms=(
                            time.perf_counter() - tool_start
                        ) * 1000,
                        error=str(error)
                    )

                else:
                    if action is not None and condition == "direct":
                        print(f"Completed: {action}", file=sys.stderr)
                    log(
                        "tool_result", model,
                        ok=approved,
                        tool=tool,
                        args=args,
                        duration_ms=(time.perf_counter() - tool_start) * 1000,
                        result=result,
                    )
                    
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False)
                })

        else:
            if not approval_denied:
                raise RuntimeError("Step limit reached.")
            answer = None

        if approval_denied and (not answer or not answer.strip()):
            answer = "An action was not approved and was not executed."

        if not answer or not answer.strip():
            raise RuntimeError("Model returned no final answer")

        log(
            "final", model,
            duration_ms=(
                time.perf_counter() - run_start
            ) * 1000,
            answer=answer
        )

        print(answer)

    except Exception as error:
        log(
            "error", model,
            ok=False,
            duration_ms=(
                time.perf_counter() - run_start
            ) * 1000,
            error=str(error)
        )

        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
