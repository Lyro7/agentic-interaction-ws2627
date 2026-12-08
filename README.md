# Agentic Human-AI Interaction

Ulm University, Winter Semester 2026/27.

The command-line agent looks up calendar events, weather, and train connections. It can also create appointments.

## Run in preview or direct mode

- **Preview** shows the proposed appointment and asks for approval before saving it. Type `y` to approve or press Enter to decline.
- **Direct** saves the appointment immediately and reports what it saved.

Both modes handle lookups without an approval prompt. Set `CONDITION` to `preview` or `direct` before running the agent.

### Windows PowerShell

```powershell
$env:CONDITION = 'preview'
python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."

$env:CONDITION = 'direct'
python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
```

### macOS (zsh or Bash)

```bash
CONDITION=preview python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."

CONDITION=direct  python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
```

Run these commands from the repository root with the virtual environment activated. PowerShell keeps the setting for later commands in the same session. The macOS examples set it for one command at a time.

## Example tasks

These commands work in either mode. In PowerShell, set `$env:CONDITION` first. On macOS, prefix each command with `CONDITION=preview` or `CONDITION=direct`.

| Task | Command |
| --- | --- |
| Check the weather | `python -m agent "Will I need an umbrella in Munich on 29 Oct 2026?"` |
| Find a train connection | `python -m agent "How can I get from Ulm to Munich by train on 29 Oct 2026?"` |
| Create an appointment | `python -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."` |

## Run from a context signal

`python -m agent --trigger` reads `context.json` from `DATA_BASE_URL` and runs once. It stops during quiet hours or when there is no signal, and prints the reason. It processes the first available signal. With a travel-time signal, it checks the calendar and train timetable before creating a block. `CONDITION` controls approval as usual.

The published context uses 29 October 2026 at 07:20, outside quiet hours (22:00 to 07:00). The timetable has no train that fits between the two appointments, so the first command reports that no solution is feasible. The second command sets `NOW` to 23:10, inside quiet hours.
[Mock context](https://github.com/jhbelz/agentic-interaction-data/blob/main/v1/context.json)

### Windows PowerShell

```powershell
$env:CONDITION = 'direct'
Remove-Item Env:NOW -ErrorAction SilentlyContinue
python -m agent --trigger

$env:NOW = '2026-10-29T23:10'
python -m agent --trigger
Remove-Item Env:NOW
```

### macOS (zsh or Bash)

```bash
unset NOW
CONDITION=direct python -m agent --trigger
NOW=2026-10-29T23:10 CONDITION=direct python -m agent --trigger
```

To test the case without a signal, serve a local copy of the mock data with `python -m http.server 8000` from the data repository root. Set `"signals": []` in the local `v1/context.json`, set `DATA_BASE_URL` to `http://localhost:8000/v1`, and run the first command again. [Mock data setup (“Ohne Netz”)](https://github.com/jhbelz/agentic-interaction-data#ohne-netz)

## Setup

Requires Python 3.11 or newer.

1. Create and activate a virtual environment.

   **Windows PowerShell**

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies.

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Create a `.env` file in the project root.

   ```env
   OPENAI_BASE_URL=https://api.groq.com/openai/v1
   MODEL=openai/gpt-oss-20b
   OPENAI_API_KEY=your_api_key
   DATA_BASE_URL=https://jhbelz.github.io/agentic-interaction-data/v1
   ```

Environment variables take precedence over `.env`.

## Calendar data and logs

New appointments are appended to `var/calendar.jsonl`. Calendar lookups read the mock data. Each run creates a JSONL file in `logs/`. The `condition` and `origin` fields identify its mode and whether it was `requested` or `triggered`. The trigger event records the signal and the time used for the decision.

Answers and reasons go to standard output. Plans, approval questions, and action reports go to standard error.

## Approval dialog and Amershi guidelines

The approval dialog falls short of **G9 (Support efficient correction)** because users who spot a wrong date or time have to decline the proposal and submit a corrected request. It also falls short of **G16 (Convey the consequences of user actions)** because the prompt leaves users to infer that `y` immediately saves the appointment and pressing Enter declines it.
