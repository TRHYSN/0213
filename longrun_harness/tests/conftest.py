from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


def _run(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\nstdout={proc.stdout}\nstderr={proc.stderr}")


@pytest.fixture()
def git_project(tmp_path: Path) -> Path:
    root = tmp_path / "target_repo"
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("# test repo\n", encoding="utf-8")
    _run(["git", "init"], root)
    _run(["git", "config", "user.name", "tester"], root)
    _run(["git", "config", "user.email", "tester@example.local"], root)
    _run(["git", "add", "-A"], root)
    _run(["git", "commit", "-m", "init", "--no-gpg-sign"], root)
    return root

