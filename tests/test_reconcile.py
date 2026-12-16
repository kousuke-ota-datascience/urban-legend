from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.status_management.reconcile import reconcile, reconcile_payload


def _cp(status, *, latest=None, pre=None, post=None):
    return SimpleNamespace(
        status=status,
        latest_review_seq=latest,
        pre_sha=pre,
        post_sha=post,
        remarks=None,
    )


def _git(*, exists=True, commit="g" * 40, blob="b" * 40):
    return SimpleNamespace(exists=exists, commit_sha=commit, blob_sha=blob)


def _review(verdict, *, seq=1, commit="g" * 40, blob="b" * 40):
    return SimpleNamespace(
        verdict=verdict,
        review_seq=seq,
        target_commit_sha=commit,
        target_blob_sha=blob,
    )


def _snapshots(cp00, git00=None, review00=None):
    outside = _cp("－（対象外）")
    cp = SimpleNamespace(
        artifacts={"00": cp00, "10": outside, "20": outside},
        issues=(),
    )
    missing_git = _git(exists=False, commit=None, blob=None)
    git = SimpleNamespace(
        artifacts={"00": git00 or _git(), "10": missing_git, "20": missing_git}
    )
    latest = {} if review00 is None else {"00": review00}
    reviews = SimpleNamespace(latest=latest, issues=())
    return cp, git, reviews


def _changes(result):
    assert len(result.mutations) == 1
    return result.mutations[0].changes


def test_initial_research_start_moves_un_to_research():
    cp, git, reviews = _snapshots(
        _cp("未"),
        git00=_git(exists=False, commit=None, blob=None),
    )
    result = reconcile(cp, git, reviews, {}, research_started={"00"})
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "調査中"}


def test_repeated_initial_research_start_is_idempotent():
    cp, git, reviews = _snapshots(
        _cp("調査中"),
        git00=_git(exists=False, commit=None, blob=None),
    )
    result = reconcile(cp, git, reviews, {}, research_started={"00"})
    assert result.outcome == "NOOP"


def test_initial_commit_moves_research_to_review_wait():
    cp, git, reviews = _snapshots(_cp("調査中", post=None))
    result = reconcile(cp, git, reviews, {})
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"post-SHA": "g" * 40, "Status": "レビュー待"}


def test_reconcile_idempotent_review_wait_no_review():
    cp, git, reviews = _snapshots(_cp("レビュー待", post="g" * 40))
    result = reconcile(cp, git, reviews, {("cp_post", "00"): "exact"})
    assert result.outcome == "NOOP"


def test_review_start_moves_initial_wait_to_reviewing():
    cp, git, reviews = _snapshots(_cp("レビュー待", post="g" * 40))
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact"},
        review_started={"00"},
    )
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "レビュー中"}


def test_active_initial_review_without_persisted_review_is_stable():
    cp, git, reviews = _snapshots(_cp("レビュー中", post="g" * 40))
    result = reconcile(cp, git, reviews, {("cp_post", "00"): "exact"})
    assert result.outcome == "NOOP"


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [("Pass", "完了"), ("Minor", "要修正"), ("Moderate", "要修正"), ("Major", "要修正")],
)
def test_new_exact_review_finishes_reviewing(verdict, expected):
    cp, git, reviews = _snapshots(
        _cp("レビュー中", latest=None, post="g" * 40),
        review00=_review(verdict),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
    )
    assert result.outcome == "UPDATE"
    changes = _changes(result)
    assert changes["Status"] == expected
    assert changes["最新レビュー版"] == 1


def test_explicit_correction_research_start_moves_needs_fix_to_research():
    cp, git, reviews = _snapshots(
        _cp("要修正", latest=1, post="g" * 40),
        review00=_review("Major", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        research_started={"00"},
    )
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "調査中"}


def test_repeated_correction_research_start_is_idempotent():
    cp, git, reviews = _snapshots(
        _cp("調査中", latest=1, post="g" * 40),
        review00=_review("Major", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        research_started={"00"},
    )
    assert result.outcome == "NOOP"


def test_active_research_does_not_roll_back_to_needs_fix():
    cp, git, reviews = _snapshots(
        _cp("調査中", latest=1, post="g" * 40),
        review00=_review("Major", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
    )
    assert result.outcome == "NOOP"


def test_research_start_on_passed_review_blocks():
    cp, git, reviews = _snapshots(
        _cp("要修正", latest=1, post="g" * 40),
        review00=_review("Pass", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        research_started={"00"},
    )
    assert result.outcome == "BLOCKED"
    assert result.mutations == ()
    assert "research_start_on_passed_review:00" in result.issues


@pytest.mark.parametrize("status", ["要修正", "調査中", "再レビュー待", "完了"])
def test_stale_review_moves_post_research_states_to_rereview(status):
    cp, git, reviews = _snapshots(
        _cp(status, latest=1, post="g" * 40),
        review00=_review("Major", seq=1, commit="o" * 40),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "left_ancestor"},
    )
    if status == "再レビュー待":
        assert result.outcome == "NOOP"
    else:
        assert result.outcome == "UPDATE"
        assert _changes(result)["Status"] == "再レビュー待"


def test_review_start_moves_rereview_wait_to_reviewing():
    cp, git, reviews = _snapshots(
        _cp("再レビュー待", latest=1, post="g" * 40),
        review00=_review("Major", seq=1, commit="o" * 40),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "left_ancestor"},
        review_started={"00"},
    )
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "レビュー中"}


def test_research_start_can_reopen_completed_passed_artifact():
    cp, git, reviews = _snapshots(
        _cp("完了", latest=1, post="g" * 40),
        review00=_review("Pass", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        research_started={"00"},
    )
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "調査中"}


def test_repeated_research_start_after_completed_reopen_is_idempotent():
    cp, git, reviews = _snapshots(
        _cp("調査中", latest=1, post="g" * 40),
        review00=_review("Pass", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        research_started={"00"},
    )
    assert result.outcome == "NOOP"


def test_review_start_can_include_unchanged_completed_artifact():
    cp, git, reviews = _snapshots(
        _cp("完了", latest=1, post="g" * 40),
        review00=_review("Pass", seq=1),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        review_started={"00"},
    )
    assert result.outcome == "UPDATE"
    assert _changes(result) == {"Status": "レビュー中"}


def test_repeated_review_start_is_idempotent():
    cp, git, reviews = _snapshots(
        _cp("レビュー中", latest=1, post="g" * 40),
        review00=_review("Major", seq=1, commit="o" * 40),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact", ("review_target", "00"): "left_ancestor"},
        review_started={"00"},
    )
    assert result.outcome == "NOOP"


def test_completed_artifact_update_becomes_rereview_wait():
    old = "o" * 40
    new = "n" * 40
    cp, git, reviews = _snapshots(
        _cp("完了", latest=1, post=old),
        git00=_git(commit=new),
        review00=_review("Pass", seq=1, commit=old),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "left_ancestor", ("review_target", "00"): "left_ancestor"},
    )
    assert result.outcome == "UPDATE"
    changes = _changes(result)
    assert changes["pre-SHA"] == old
    assert changes["post-SHA"] == new
    assert changes["Status"] == "再レビュー待"


def test_artifact_change_during_review_blocks():
    old = "o" * 40
    new = "n" * 40
    cp, git, reviews = _snapshots(
        _cp("レビュー中", latest=1, post=old),
        git00=_git(commit=new),
        review00=_review("Pass", seq=1, commit=old),
    )
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "left_ancestor", ("review_target", "00"): "left_ancestor"},
    )
    assert result.outcome == "BLOCKED"
    assert result.mutations == ()
    assert "artifact_changed_during_review:00" in result.issues


def test_target_outside_is_never_inferred_or_cleared():
    cp, git, reviews = _snapshots(_cp("－（対象外）"))
    result = reconcile(cp, git, reviews, {})
    assert result.outcome == "NOOP"


def test_diverged_controlplane_blocks_without_mutation():
    cp, git, reviews = _snapshots(_cp("レビュー待", post="x" * 40))
    result = reconcile(cp, git, reviews, {("cp_post", "00"): "diverged"})
    assert result.outcome == "BLOCKED"
    assert result.mutations == ()
    assert "unsafe_controlplane_sha_relation:00:diverged" in result.issues


def test_conflicting_task_start_events_block():
    cp, git, reviews = _snapshots(_cp("レビュー待", post="g" * 40))
    result = reconcile(
        cp,
        git,
        reviews,
        {("cp_post", "00"): "exact"},
        research_started={"00"},
        review_started={"00"},
    )
    assert result.outcome == "BLOCKED"
    assert result.mutations == ()
    assert "conflicting_task_start_events:00" in result.issues


def test_reconcile_payload_is_json_friendly():
    payload = {
        "controlplane": {
            "issues": [],
            "artifacts": {
                "00": {
                    "status": "要修正",
                    "latest_review_seq": 1,
                    "pre_sha": None,
                    "post_sha": "g" * 40,
                    "remarks": None,
                },
                "10": {
                    "status": "－（対象外）",
                    "latest_review_seq": None,
                    "pre_sha": None,
                    "post_sha": None,
                    "remarks": None,
                },
                "20": {
                    "status": "－（対象外）",
                    "latest_review_seq": None,
                    "pre_sha": None,
                    "post_sha": None,
                    "remarks": None,
                },
            },
        },
        "git": {
            "artifacts": {
                "00": {"exists": True, "commit_sha": "g" * 40, "blob_sha": "b" * 40},
                "10": {"exists": False, "commit_sha": None, "blob_sha": None},
                "20": {"exists": False, "commit_sha": None, "blob_sha": None},
            }
        },
        "review": {
            "issues": [],
            "latest": {
                "00": {
                    "verdict": "Major",
                    "review_seq": 1,
                    "target_commit_sha": "g" * 40,
                    "target_blob_sha": "b" * 40,
                }
            },
        },
        "relations": {
            "cp_post:00": "exact",
            "review_target:00": "exact",
        },
        "events": {"research_started": ["00"], "review_started": []},
    }
    result = reconcile_payload(payload)
    assert result == {
        "outcome": "UPDATE",
        "summary": "1 artifact state(s) require synchronization",
        "issues": [],
        "mutations": [{"artifact": "00", "changes": {"Status": "調査中"}}],
    }


@pytest.mark.parametrize(("version", "quality_gate_pass", "expected"), [
    ("1.1", True, "要修正"),
    ("1.2", True, "完了"),
    ("1.2", False, "要修正"),
])
def test_minor_acceptance_generation(version, quality_gate_pass, expected):
    fact = _review("Minor")
    fact.schema_version = version
    fact.quality_gate_pass = quality_gate_pass
    cp, git, reviews = _snapshots(
        _cp("レビュー中", latest=None, post="g" * 40), review00=fact
    )
    result = reconcile(
        cp, git, reviews, {("cp_post", "00"): "exact", ("review_target", "00"): "exact"}
    )
    assert result.outcome == "UPDATE"
    assert _changes(result)["Status"] == expected


def test_legacy_minor_can_start_reassessment_without_correction():
    fact = _review("Minor")
    fact.schema_version = "1.1"
    cp, git, reviews = _snapshots(
        _cp("要修正", latest=1, post="g" * 40), review00=fact
    )
    result = reconcile(
        cp, git, reviews, {("cp_post", "00"): "exact", ("review_target", "00"): "exact"},
        review_started={"00"}
    )
    assert result.outcome == "UPDATE"
    assert _changes(result)["Status"] == "レビュー中"


@pytest.mark.parametrize("event_seq, stale, expected", [
    (7, False, "UPDATED"),
    (6, False, "BLOCKED"),
    (7, True, "BLOCKED"),
])
def test_unchanged_challenge_review_start_requires_exact_blocking_cycle(event_seq, stale, expected):
    cp = SimpleNamespace(artifacts={
        a: _cp("要修正" if a == "00" else "完了", latest=7, post="g" * 40)
        for a in ("00", "10", "20")
    }, issues=())
    git = SimpleNamespace(artifacts={a: _git() for a in ("00", "10", "20")})
    reviews = SimpleNamespace(latest={
        a: _review("Moderate" if a == "00" else "Pass", seq=7)
        for a in ("00", "10", "20")
    }, issues=())
    relations = {
        (kind, a): ("left_ancestor" if stale and kind == "review_target" and a == "00" else "exact")
        for kind in ("cp_post", "review_target") for a in ("00", "10", "20")
    }
    result = reconcile(cp, git, reviews, relations, review_started={"00", "10", "20"},
                       challenge_review_seq=event_seq)
    # The reconcile outcome for a nonempty mutation plan is UPDATE, not sync's UPDATED.
    if expected == "UPDATED":
        assert result.outcome not in {"BLOCKED", "ERROR"}
        assert len(result.mutations) == 3
        assert all(m.changes == {"Status": "レビュー中"} for m in result.mutations)
    else:
        assert result.outcome == "BLOCKED"
        assert not result.mutations
        assert "invalid_challenge_review_start" in result.issues
