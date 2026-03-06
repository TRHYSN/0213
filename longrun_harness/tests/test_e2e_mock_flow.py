from pathlib import Path

from longrun.orchestrator import LongRunOrchestrator


def test_e2e_two_sessions_increment(git_project: Path, tmp_path: Path) -> None:
    orch = LongRunOrchestrator(db_path=tmp_path / "state.db")
    created = orch.create_project(project_root=str(git_project), provider="mock")
    project_id = created["project"]["project_id"]

    r1 = orch.run_session(project_id=project_id, session_budget=1, auto_commit_enabled=False, dry_run=False)
    assert r1["reports"][0]["processed_feature"] is not None

    s1 = orch.get_status(project_id)
    passed_after_r1 = s1["features_passed"]
    assert passed_after_r1 >= 1

    r2 = orch.run_session(project_id=project_id, session_budget=1, auto_commit_enabled=False, dry_run=False)
    assert r2["reports"][0]["status"] in {"success", "failed", "no_pending_features"}

    s2 = orch.get_status(project_id)
    assert s2["features_passed"] >= passed_after_r1
    latest = s2["latest_session"]
    assert latest is not None
    assert Path(latest["report_json_path"]).exists()

