from pathlib import Path

from fastapi.testclient import TestClient

from longrun.api import create_app


def test_api_project_lifecycle(git_project: Path, tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "state.db")
    client = TestClient(app)

    resp = client.post(
        "/v1/projects",
        json={
            "project_root": str(git_project),
            "provider": "mock",
            "task_template": "coding",
            "name": "api-test",
        },
    )
    assert resp.status_code == 200
    project_id = resp.json()["project"]["project_id"]

    status_resp = client.get(f"/v1/projects/{project_id}")
    assert status_resp.status_code == 200

    run_resp = client.post(
        f"/v1/projects/{project_id}/sessions/run",
        json={"session_budget": 1, "auto_commit": False, "dry_run": False},
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert len(run_data["reports"]) >= 1

