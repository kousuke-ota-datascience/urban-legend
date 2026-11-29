import subprocess
from types import SimpleNamespace

import pytest

from src.status_management import git_state
from src.status_management.reconcile import reconcile
from src.status_management.sync_controlplane import _relations


@pytest.mark.parametrize("followup_import", [False, True])
def test_imported_artifact_applicability(tmp_path, monkeypatch, followup_import):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "root", "--allow-empty")
    root = git("rev-parse", "HEAD")
    path = tmp_path / "canonical.json"
    path.write_text("imported\n")
    git("add", path.name)
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "import")
    imported = git("rev-parse", "HEAD")
    blob = git("rev-parse", f"HEAD:{path.name}")

    other_path = tmp_path / "copied.json"
    other_path.write_bytes(path.read_bytes())
    git("add", other_path.name)
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "copy")
    path.write_text("edited\n")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qam", "edit")
    path.write_bytes(other_path.read_bytes())
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qam", "restore")
    updated = git("rev-parse", "HEAD")
    old_current, old_stale, stale_blob = "1" * 40, "2" * 40, "3" * 40
    monkeypatch.setattr(git_state, "_standalone_import", lambda: {
        "import_commit": root if followup_import else imported,
        "artifacts": {path.name: {
            **({"import_commit": imported} if followup_import else {}),
            "old_current": old_current,
            "blob": blob,
            "stale": {old_stale: stale_blob},
        }},
    })

    def relation(sha, *, target=None, commit=imported, file=path, current_blob=blob):
        artifact = git_state.GitArtifactState("00", file, True, commit, current_blob)
        return git_state.imported_artifact_relation(
            sha, artifact, repo=tmp_path, target_blob_sha=target,
        )

    assert git_state.compare_commits(old_current, imported, repo=tmp_path) == "missing"
    assert relation(old_current, target=blob) == "exact"
    assert relation(old_stale, target=stale_blob) == "left_ancestor"
    assert relation(old_current, target=blob, commit=updated) == "left_ancestor"
    assert relation(old_stale, target=blob) == "missing"
    assert relation(old_current, target=stale_blob) == "missing"
    assert relation(old_current, current_blob=stale_blob) == "missing"
    assert relation(old_current, file=other_path, commit=updated) == "missing"
    assert relation(old_current, commit="4" * 40) == "missing"
    assert relation("5" * 40, target=blob) == "missing"

    cp = SimpleNamespace(artifacts={
        a: SimpleNamespace(
            status="完了" if a == "00" else "未",
            latest_review_seq=1 if a == "00" else None,
            pre_sha=None,
            post_sha=old_current if a == "00" else None,
            remarks=None,
        ) for a in ("00", "10", "20")
    })
    snapshot = git_state.GitSnapshot("0001", tmp_path, {
        "00": git_state.GitArtifactState("00", path, True, imported, blob),
    })
    reviews = SimpleNamespace(latest={
        "00": SimpleNamespace(
            target_commit_sha=old_current, target_blob_sha=blob, review_seq=1, verdict="Pass",
        ),
    })
    assert reconcile(cp, snapshot, reviews, _relations(cp, snapshot, reviews)).outcome == "NOOP"

    snapshot.artifacts["00"] = git_state.GitArtifactState("00", path, True, updated, blob)
    plan = reconcile(cp, snapshot, reviews, _relations(cp, snapshot, reviews))
    assert plan.outcome == "UPDATE"
    assert plan.mutations[0].changes == {
        "Status": "再レビュー待", "pre-SHA": old_current, "post-SHA": updated,
    }
