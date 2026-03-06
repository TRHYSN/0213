from pathlib import Path

from longrun.orchestrator import LongRunOrchestrator


def test_orchestrator_init_and_run_once(git_project: Path, tmp_path: Path) -> None:
    db_path = tmp_path / "state.db"
    orch = LongRunOrchestrator(db_path=db_path)

    created = orch.create_project(project_root=str(git_project), provider="mock")
    project_id = created["project"]["project_id"]

    status0 = orch.get_status(project_id)
    assert status0["features_total"] >= 1
    assert status0["features_passed"] == 0

    result = orch.run_session(project_id=project_id, session_budget=1, auto_commit_enabled=True, dry_run=False)
    assert result["reports"]
    report = result["reports"][0]
    assert report["status"] in {"success", "failed", "no_pending_features"}
    assert Path(report["artifacts"]["feature_list"]).exists()
    assert Path(report["artifacts"]["progress"]).exists()

