import json
from pathlib import Path

from longrun.cli import run_cli


def test_cli_init_run_status(git_project: Path, tmp_path: Path, capsys) -> None:
    db_path = tmp_path / "state.db"

    code_init = run_cli(
        [
            "--db-path",
            str(db_path),
            "init",
            "--project-root",
            str(git_project),
            "--provider",
            "mock",
        ]
    )
    assert code_init == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    project_id = payload["project"]["project_id"]

    code_run = run_cli(
        [
            "--db-path",
            str(db_path),
            "run",
            "--project-id",
            project_id,
            "--session-budget",
            "1",
            "--auto-commit",
            "false",
        ]
    )
    assert code_run == 0

    code_status = run_cli(["--db-path", str(db_path), "status", "--project-id", project_id])
    assert code_status == 0

