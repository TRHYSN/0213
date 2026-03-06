from __future__ import annotations

import subprocess
from pathlib import Path


def _run_git(project_root: Path, args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(project_root),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def is_git_repo(project_root: Path) -> bool:
    code, out, _ = _run_git(project_root, ["rev-parse", "--is-inside-work-tree"])
    return code == 0 and out.lower() == "true"


def current_head(project_root: Path) -> str | None:
    code, out, _ = _run_git(project_root, ["rev-parse", "HEAD"])
    if code != 0:
        return None
    return out or None


def has_changes(project_root: Path) -> bool:
    code, out, _ = _run_git(project_root, ["status", "--porcelain"])
    return code == 0 and bool(out.strip())


def recent_log(project_root: Path, limit: int = 20) -> str:
    code, out, err = _run_git(project_root, ["log", "--oneline", f"-{limit}"])
    if code != 0:
        return f"(git log unavailable: {err})"
    return out


def write_git_patch(project_root: Path, patch_path: Path) -> Path:
    patch_path.parent.mkdir(parents=True, exist_ok=True)
    code, out, err = _run_git(project_root, ["diff", "--binary"])
    if code != 0:
        raise RuntimeError(f"git diff failed: {err}")
    patch_path.write_text(out + "\n", encoding="utf-8")
    return patch_path


def apply_patch_file(project_root: Path, patch_path: Path) -> tuple[bool, str]:
    code, out, err = _run_git(project_root, ["apply", "--whitespace=nowarn", str(patch_path)])
    if code == 0:
        return True, out
    return False, err or out


def auto_commit(project_root: Path, message: str) -> str | None:
    if not is_git_repo(project_root):
        return None
    if not has_changes(project_root):
        return current_head(project_root)

    code, _, err = _run_git(project_root, ["add", "-A"])
    if code != 0:
        raise RuntimeError(f"git add failed: {err}")

    code, _, err = _run_git(project_root, ["commit", "-m", message, "--no-gpg-sign"])
    if code != 0 and "Please tell me who you are" in err:
        _run_git(project_root, ["config", "user.name", "longrun-bot"])
        _run_git(project_root, ["config", "user.email", "longrun-bot@example.local"])
        code, _, err = _run_git(project_root, ["commit", "-m", message, "--no-gpg-sign"])
    if code != 0 and "nothing to commit" not in err.lower():
        raise RuntimeError(f"git commit failed: {err}")

    return current_head(project_root)


def rollback_to_head(project_root: Path, baseline_head: str | None) -> None:
    if not baseline_head:
        return
    _run_git(project_root, ["reset", "--hard", baseline_head])
