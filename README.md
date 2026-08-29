# DoneGate: Evidence Before Approval

DoneGate is a fail-closed gate for coding-agent work. It asks an Ollama model to map a ticket's acceptance criteria to permitted evidence checks, then independently reruns those checks and computes the verdict in code.

The model never decides whether work ships:

- `SHIP`: every criterion has confirmed evidence and nothing is disconfirmed.
- `HOLD`: at least one criterion is disproven.
- `INSUFFICIENT`: no criterion is disproven, but at least one criterion lacks evidence.

## Quick start

Requirements:

- Python 3.11+
- A reachable Ollama server with a model already installed

Configure the required Ollama dependency:

```powershell
$env:OLLAMA_BASE_URL = "https://your-ollama-vps.example.com"
$env:OLLAMA_MODEL = "your-installed-model"
# Set this only if your reverse proxy requires bearer authentication.
$env:OLLAMA_API_KEY = "your-secret"
```

Run a verification:

```powershell
python -m donegate verify fixtures\tasks\01_complete.json
```

Run the fixture evaluation suite:

```powershell
python -m donegate evaluate fixtures\tasks
```

If Ollama is unavailable, DoneGate fails closed and returns `INSUFFICIENT`; it never bypasses the agent or fabricates a `SHIP` verdict.

## Design

Each task contains a ticket, acceptance criteria, and an allow-listed evidence catalog. The agent can cite only evidence IDs from that catalog. The ledger executes each cited check itself:

- file existence checks
- fixed command checks with captured exit code and output

The command runner does not use a shell and rejects paths that escape the fixture workspace. For production use, run the workspace in a container or equivalent sandbox. The fixture suite uses synthetic repositories and local commands only.

## Evaluation thesis

The included fixtures target reviewers that trust persuasive summaries or green but incomplete tests:

- incomplete feature with green unit tests
- broken frozen consumer
- missing required environment configuration
- unsupported completion claim with no evidence
- weakened/deleted test detected by an independent contract check

The main metric is false-`SHIP` rate. The useful secondary metrics are correct `HOLD` rate, `INSUFFICIENT` rate, evidence coverage, and unsupported-claim count.

## Repository layout

```text
donegate/          Core models, Ollama client, checks, ledger, and CLI
fixtures/tasks/    Task definitions and expected verdicts
fixtures/workspaces/
tests/             Offline unit tests with a stub agent
```
