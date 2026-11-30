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

New appointments are appended to `var/calendar.jsonl`. Calendar lookups read the mock data. Each run creates a JSONL file in `logs/` with the active condition on every line.

## Approval dialog and Amershi guidelines

The approval dialog falls short of **G9 (Support efficient correction)** because users who spot a wrong date or time have to decline the proposal and submit a corrected request. It also falls short of **G16 (Convey the consequences of user actions)** because the prompt leaves users to infer that `y` immediately saves the appointment and pressing Enter declines it.
