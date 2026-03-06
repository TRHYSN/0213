from pathlib import Path

from longrun.models import ProgressEntry
from longrun.storage.file_store import FileStore
from longrun.storage.sqlite_store import SQLiteStore


def test_file_store_bootstrap_and_progress(tmp_path: Path) -> None:
    store = FileStore()
    project_root = tmp_path / "project"
    project_root.mkdir()

    created = store.bootstrap_coding_files(project_root)
    assert "feature_list" in created
    assert store.feature_list_path(project_root).exists()

    features = store.load_features(project_root)
    assert len(features) >= 1

    entry = ProgressEntry(session_id="s1", selected_feature_id=features[0].id, actions=["a"], result="passed")
    store.append_progress(project_root, entry)
    tail = store.read_progress_tail(project_root)
    assert "Session s1" in tail


def test_sqlite_lock_and_project(tmp_path: Path) -> None:
    db = SQLiteStore(tmp_path / "state.db")
    ok = db.acquire_lock("p1", "owner1")
    assert ok is True
    ok2 = db.acquire_lock("p1", "owner2")
    assert ok2 is False
    db.release_lock("p1", "owner1")
    ok3 = db.acquire_lock("p1", "owner2")
    assert ok3 is True

