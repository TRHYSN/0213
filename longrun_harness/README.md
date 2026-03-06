# LongRun Harness

LongRun Harness is a Python framework for long-running, multi-session agent workflows.
It implements:

- Initializer + coding-session loop
- Feature-driven incremental execution (default: one feature per session)
- File + SQLite mixed state persistence
- Provider-agnostic adapters (`anthropic`, `openai`, `mock`)
- CLI + FastAPI interfaces
- Patch/report/git trace for each session

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Initialize a target project:

```powershell
python -m longrun.cli init --project-root F:\path\to\target --provider mock
```

Run one incremental session:

```powershell
python -m longrun.cli run --project-id <project_id> --session-budget 1 --auto-commit true
```

Check status:

```powershell
python -m longrun.cli status --project-id <project_id>
```

Start API service:

```powershell
python -m longrun.cli serve --host 127.0.0.1 --port 8000
```

## Layout in target project

After initialization, the target project receives:

- `.longrun/feature_list.json`
- `.longrun/progress.md`
- `.longrun/init.ps1` and `.longrun/init.sh`
- `.longrun/patches/`
- `.longrun/reports/`

Detailed usage and architecture notes are in:

- `docs/MANUAL_ZH.md`
- `docs/REPORT_ZH.md`
