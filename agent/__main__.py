import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

from dotenv import load_dotenv

from .trigger import run_trigger
from .workflow import execute_tool, run_task

PROJECT_DIR = Path(__file__).resolve().parent.parent

def write_log(
    log_file,
    run_id,
    condition,
    origin,
    model,
    event,
    *,
    ok=True,
    tool=None,
    args=None,
    duration_ms=0,
    **extra):
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "event": event,
        "condition": condition,
        "origin": origin,
        "tool": tool,
        "args": args,
        "ok": ok,
        "model": model,
        "duration_ms": round(duration_ms, 2),
        **extra,
    }
    with log_file.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")

def main():
    args = sys.argv[1:]
    triggered = args[:1] == ["--trigger"]
    if triggered and len(args) > 1:
        print("Error: --trigger cannot be combined with a task.", file=sys.stderr)
        return 2

    load_dotenv(PROJECT_DIR / ".env", override=False)
    condition = os.environ.get("CONDITION")
    if condition not in {"preview", "direct"}:
        print("Error: Set CONDITION to preview or direct.", file=sys.stderr)
        return 1

    log_dir = PROJECT_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    run_id = str(uuid.uuid4())
    origin = "triggered" if triggered else "requested"
    model = None if triggered else os.environ.get("MODEL")
    log = partial(write_log, log_dir / f"{run_id}.jsonl", run_id, condition, origin, model)
    call_tool = partial(execute_tool, condition=condition, log=log)
    run_start = time.perf_counter()

    try:
        if triggered:
            answer = run_trigger(log, call_tool)
        else:
            if model is None:
                raise KeyError("MODEL")
            question = " ".join(args)
            log("user_task", args={"question": question})
            if not question.strip():
                raise ValueError("No question provided.")
            answer = run_task(question, model, log, call_tool)
        log("final", duration_ms=(time.perf_counter() - run_start) * 1000, answer=answer)
        print(answer)
    except Exception as error:
        log(
            "error",
            ok=False,
            duration_ms=(time.perf_counter() - run_start) * 1000,
            error=str(error))
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
