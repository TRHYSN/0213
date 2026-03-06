from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException

from longrun.config import default_db_path
from longrun.models import CreateProjectRequest, RunSessionRequest, UpdateWebhookRequest
from longrun.orchestrator import LongRunOrchestrator


def create_app(db_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="LongRun Harness API", version="0.1.0")
    orchestrator = LongRunOrchestrator(db_path=db_path or default_db_path())

    @app.post("/v1/projects")
    def create_project(payload: CreateProjectRequest) -> dict:
        try:
            return orchestrator.create_project(
                project_root=payload.project_root,
                task_template=payload.task_template,
                provider=payload.provider,
                name=payload.name,
                webhook_url=payload.webhook_url,
                config=payload.config,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/v1/projects/{project_id}")
    def get_project(project_id: str) -> dict:
        try:
            return orchestrator.get_status(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/v1/projects/{project_id}/sessions/run")
    def run_session(project_id: str, payload: RunSessionRequest) -> dict:
        try:
            return orchestrator.run_session(
                project_id=project_id,
                session_budget=payload.session_budget,
                auto_commit_enabled=payload.auto_commit,
                dry_run=payload.dry_run,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/v1/projects/{project_id}/sessions/{session_id}")
    def get_session(project_id: str, session_id: str) -> dict:
        try:
            result = orchestrator.get_session_detail(session_id)
            if result["session"]["project_id"] != project_id:
                raise HTTPException(status_code=404, detail="session does not belong to project")
            return result
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/v1/projects/{project_id}/reports/latest")
    def get_latest_report(project_id: str) -> dict:
        try:
            return orchestrator.get_latest_report(project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/v1/projects/{project_id}/webhook")
    def set_webhook(project_id: str, payload: UpdateWebhookRequest) -> dict:
        try:
            return orchestrator.update_webhook(project_id, payload.webhook_url)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    return app


app = create_app()

