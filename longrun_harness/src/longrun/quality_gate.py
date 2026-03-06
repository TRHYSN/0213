from __future__ import annotations

import subprocess
from pathlib import Path

from longrun.models import CommandResult, QualityGateResult


class QualityGateRunner:
    def run(
        self,
        *,
        project_root: Path,
        commands: list[str],
        retries: int = 1,
        timeout_s: int = 180,
        dry_run: bool = False,
    ) -> QualityGateResult:
        if dry_run:
            return QualityGateResult(passed=True, retries=retries, note="dry_run_skip")
        if not commands:
            return QualityGateResult(passed=True, retries=retries, note="no_commands")

        results: list[CommandResult] = []
        for command in commands:
            success = False
            for attempt in range(1, retries + 2):
                proc = subprocess.run(
                    command,
                    cwd=str(project_root),
                    shell=True,
                    text=True,
                    capture_output=True,
                    timeout=timeout_s,
                    check=False,
                )
                record = CommandResult(
                    command=command,
                    returncode=proc.returncode,
                    stdout=proc.stdout[-4000:],
                    stderr=proc.stderr[-4000:],
                    attempt=attempt,
                )
                results.append(record)
                if proc.returncode == 0:
                    success = True
                    break
            if not success:
                return QualityGateResult(
                    passed=False,
                    commands=results,
                    retries=retries,
                    note=f"command_failed:{command}",
                )
        return QualityGateResult(passed=True, commands=results, retries=retries, note="all_passed")

