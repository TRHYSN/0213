from __future__ import annotations

from longrun.models import RunReport


def build_session_markdown(report: RunReport) -> str:
    failures = report.failures or []
    failure_text = "\n".join([f"- {x}" for x in failures]) if failures else "- (none)"

    lines = [
        f"# Session Report: {report.session_id}",
        "",
        "## Summary",
        f"- Project: `{report.project_id}`",
        f"- Status: `{report.status}`",
        f"- Provider: `{report.provider}`",
        f"- Task Template: `{report.task_template}`",
        f"- Started At: `{report.started_at}`",
        f"- Ended At: `{report.ended_at}`",
        f"- Processed Feature: `{report.processed_feature or ''}`",
        f"- Next Feature: `{report.next_feature or ''}`",
        "",
        "## Narrative",
        report.summary or "(empty)",
        "",
        "## Failures",
        failure_text,
        "",
        "## Tests",
        "```json",
        report.tests.__repr__(),
        "```",
        "",
        "## Git",
        "```json",
        report.git.__repr__(),
        "```",
        "",
        "## Artifacts",
    ]
    for key, value in report.artifacts.items():
        lines.append(f"- `{key}`: `{value}`")
    if not report.artifacts:
        lines.append("- (none)")
    lines.append("")
    return "\n".join(lines)

