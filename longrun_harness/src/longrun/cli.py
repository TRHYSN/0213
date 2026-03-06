from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import uvicorn

from longrun.config import default_db_path, load_yaml_config
from longrun.orchestrator import LongRunOrchestrator


def _str_to_bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="LongRun extensible harness CLI")
    parser.add_argument("--db-path", default="", help="Path to SQLite state DB")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize project scaffolding and register project")
    p_init.add_argument("--project-root", required=True, help="Target project root directory")
    p_init.add_argument("--task-template", default="coding", help="Task template name")
    p_init.add_argument("--provider", default="mock", help="Provider: anthropic|openai|mock")
    p_init.add_argument("--name", default="LongRun Project", help="Project display name")
    p_init.add_argument("--webhook-url", default="", help="Optional webhook callback URL")
    p_init.add_argument("--config-file", default="", help="Optional YAML config override")

    p_run = sub.add_parser("run", help="Run one or more long-run sessions")
    p_run.add_argument("--project-id", required=True, help="Project id")
    p_run.add_argument("--session-budget", type=int, default=1, help="How many sessions to run in sequence")
    p_run.add_argument("--auto-commit", default="true", help="Whether to auto commit on success")
    p_run.add_argument("--dry-run", action="store_true", help="Skip writes and checks")

    p_status = sub.add_parser("status", help="Show project status")
    p_status.add_argument("--project-id", required=True, help="Project id")

    p_report = sub.add_parser("report", help="Show latest report")
    p_report.add_argument("--project-id", required=True, help="Project id")
    p_report.add_argument("--format", default="json", choices=["json", "md"], help="Output format")

    p_serve = sub.add_parser("serve", help="Run FastAPI service")
    p_serve.add_argument("--host", default="127.0.0.1", help="Host")
    p_serve.add_argument("--port", type=int, default=8000, help="Port")

    return parser


def _orchestrator_from_args(args: argparse.Namespace) -> LongRunOrchestrator:
    db_path = Path(args.db_path).resolve() if args.db_path else default_db_path()
    return LongRunOrchestrator(db_path=db_path)


def run_cli(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "serve":
        if args.db_path:
            os.environ["LONGRUN_DB_PATH"] = str(Path(args.db_path).resolve())
        uvicorn.run("longrun.api:app", host=args.host, port=args.port, reload=False)
        return 0

    orchestrator = _orchestrator_from_args(args)

    if args.command == "init":
        cfg: dict[str, Any] = {}
        if args.config_file:
            cfg = load_yaml_config(Path(args.config_file))
        payload = orchestrator.create_project(
            project_root=args.project_root,
            task_template=args.task_template,
            provider=args.provider,
            name=args.name,
            webhook_url=(args.webhook_url or None),
            config=cfg,
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "run":
        payload = orchestrator.run_session(
            project_id=args.project_id,
            session_budget=args.session_budget,
            auto_commit_enabled=_str_to_bool(args.auto_commit),
            dry_run=bool(args.dry_run),
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "status":
        payload = orchestrator.get_status(args.project_id)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "report":
        payload = orchestrator.get_latest_report(args.project_id)
        report = payload.get("report")
        if args.format == "md" and report:
            session_id = report.get("session_id")
            project = orchestrator.get_project(args.project_id)
            md_path = Path(project.root_path) / ".longrun" / "reports" / f"{session_id}.md"
            if md_path.exists():
                print(md_path.read_text(encoding="utf-8", errors="replace"))
                return 0
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    parser.error("Unsupported command")
    return 2


def main() -> None:
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()

