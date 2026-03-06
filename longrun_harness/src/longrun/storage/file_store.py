from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from longrun.config import DEFAULT_LONGRUN_DIR
from longrun.models import FeatureItem, ProgressEntry, RunReport


DEFAULT_TEMPLATE_TEXT: dict[str, str] = {
    "feature_list.template.json": json.dumps(
        {
            "features": [
                {
                    "id": "F001_bootstrap_environment",
                    "category": "functional",
                    "description": "项目可通过 init 脚本启动基础开发环境",
                    "steps": ["阅读 init 脚本", "执行基础环境检查", "记录成功或失败结果"],
                    "passes": False,
                    "priority": 100,
                    "tags": ["bootstrap", "environment"],
                }
            ]
        },
        ensure_ascii=False,
        indent=2,
    ),
    "progress.template.md": (
        "# LongRun Progress Log\n\n"
        "本文件记录每个 coding session 的执行摘要，供后续上下文窗口快速接续。\n"
    ),
    "init.template.ps1": (
        "# LongRun initializer script (PowerShell)\n"
        "Write-Host \"[longrun:init] start environment bootstrap\"\n"
    ),
    "init.template.sh": (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "echo \"[longrun:init] start environment bootstrap\"\n"
    ),
}


class FileStore:
    def __init__(self, longrun_dir_name: str = DEFAULT_LONGRUN_DIR, templates_root: Path | None = None) -> None:
        self.longrun_dir_name = longrun_dir_name
        if templates_root is None:
            templates_root = Path(__file__).resolve().parents[3] / "templates" / "coding"
        self.templates_root = templates_root

    def longrun_dir(self, project_root: Path) -> Path:
        return project_root / self.longrun_dir_name

    def feature_list_path(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "feature_list.json"

    def progress_path(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "progress.md"

    def patches_dir(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "patches"

    def reports_dir(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "reports"

    def init_ps1_path(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "init.ps1"

    def init_sh_path(self, project_root: Path) -> Path:
        return self.longrun_dir(project_root) / "init.sh"

    def ensure_layout(self, project_root: Path) -> None:
        root = self.longrun_dir(project_root)
        for path in [root, self.patches_dir(project_root), self.reports_dir(project_root)]:
            path.mkdir(parents=True, exist_ok=True)

    def _read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8", errors="replace")

    def _write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _load_template(self, file_name: str) -> str:
        path = self.templates_root / file_name
        if path.exists():
            return self._read_text(path)
        if file_name in DEFAULT_TEMPLATE_TEXT:
            return DEFAULT_TEMPLATE_TEXT[file_name]
        raise FileNotFoundError(f"Template not found: {path}")

    def bootstrap_coding_files(self, project_root: Path) -> dict[str, str]:
        self.ensure_layout(project_root)
        created: dict[str, str] = {}

        feature_path = self.feature_list_path(project_root)
        if not feature_path.exists():
            self._write_text(feature_path, self._load_template("feature_list.template.json"))
            created["feature_list"] = str(feature_path)

        progress_path = self.progress_path(project_root)
        if not progress_path.exists():
            self._write_text(progress_path, self._load_template("progress.template.md"))
            created["progress"] = str(progress_path)

        init_ps1 = self.init_ps1_path(project_root)
        if not init_ps1.exists():
            self._write_text(init_ps1, self._load_template("init.template.ps1"))
            created["init_ps1"] = str(init_ps1)

        init_sh = self.init_sh_path(project_root)
        if not init_sh.exists():
            self._write_text(init_sh, self._load_template("init.template.sh"))
            created["init_sh"] = str(init_sh)

        return created

    def load_features(self, project_root: Path) -> list[FeatureItem]:
        path = self.feature_list_path(project_root)
        if not path.exists():
            return []
        data = json.loads(self._read_text(path))
        raw_items = data.get("features", data)
        if not isinstance(raw_items, list):
            raise ValueError("feature_list.json must be a list or {\"features\": [...]}")
        return [FeatureItem.model_validate(item) for item in raw_items]

    def save_features(self, project_root: Path, features: list[FeatureItem]) -> None:
        path = self.feature_list_path(project_root)
        payload = {"features": [f.model_dump() for f in features]}
        self._write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))

    def append_progress(self, project_root: Path, entry: ProgressEntry) -> None:
        path = self.progress_path(project_root)
        lines = [
            "",
            f"## Session {entry.session_id}",
            f"- Timestamp: {entry.timestamp}",
            f"- Feature: {entry.selected_feature_id}",
            f"- Result: {entry.result}",
            "- Actions:",
        ]
        if entry.actions:
            lines.extend([f"  - {action}" for action in entry.actions])
        else:
            lines.append("  - (none)")
        lines.append("- Blockers:")
        if entry.blockers:
            lines.extend([f"  - {item}" for item in entry.blockers])
        else:
            lines.append("  - (none)")
        lines.append("")
        current = self._read_text(path) if path.exists() else "# LongRun Progress Log\n"
        self._write_text(path, current.rstrip() + "\n" + "\n".join(lines))

    def read_progress_tail(self, project_root: Path, max_chars: int = 4000) -> str:
        path = self.progress_path(project_root)
        if not path.exists():
            return ""
        text = self._read_text(path)
        if len(text) <= max_chars:
            return text
        return text[-max_chars:]

    def save_provider_patch(self, project_root: Path, session_id: str, patch_text: str) -> Path:
        path = self.patches_dir(project_root) / f"{session_id}.patch"
        self._write_text(path, patch_text.strip() + "\n")
        return path

    def save_report(self, project_root: Path, report: RunReport, markdown: str) -> tuple[Path, Path]:
        report_base = self.reports_dir(project_root) / report.session_id
        json_path = report_base.with_suffix(".json")
        md_path = report_base.with_suffix(".md")
        self._write_text(json_path, json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
        self._write_text(md_path, markdown)
        return json_path, md_path

    def latest_report_json(self, project_root: Path) -> dict[str, Any] | None:
        report_dir = self.reports_dir(project_root)
        if not report_dir.exists():
            return None
        items = sorted(report_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not items:
            return None
        return json.loads(self._read_text(items[0]))
