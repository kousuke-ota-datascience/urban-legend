from __future__ import annotations

import copy
import json

import pytest

from src.orchestration import review_challenge as challenge


def finding(severity="Moderate"):
    return {
        "finding_id": "F001", "severity": severity,
        "rationale": "Requirement: rule A Policy: applicable to scope Defect: unsupported claim Alternative: existing evidence does not support it",
        "impact": "Consequence: mandatory attribution cannot be established",
    }


def reviews():
    return {
        "00": {"findings": [finding()]},
        "10": {"findings": [], "reconstruction": {
            "blind_decode": "fixed narrative",
            "probes": [{"probe_id": "P01", "blind": "fixed probe"}],
            "coverage_audit": [{"content_ref": "CNT-001", "blind_reconstruction": "fixed meaning"}],
        }},
        "20": {"findings": []},
    }


def bundle():
    return {"00": {
        "review_seq": 4, "target": {"commit_sha": "a" * 40, "blob_sha": "b" * 40},
        "findings": [finding()],
    }}


def response(decision="CHALLENGE"):
    return {"artifact": "00", "finding_id": "F001", "decision": decision, "reason": "Specific evidence"}


def adjudication(**overrides):
    return {
        "review_changes": {},
        "history_assessment": {a: "Specific history assessment" for a in challenge.ARTIFACTS},
        "challenge_outcomes": [{
            "artifact": "00", "finding_id": "F001", "outcome": "UPHELD",
            "reason": "Specific rule and counterevidence", "final_ref": "00:F001",
        }],
        **overrides,
    }


@pytest.mark.parametrize("field,value", [
    ("rationale", "Requirement: rule Policy: Defect: defect Alternative: alternative"),
    ("rationale", "generic rationale"),
    ("impact", "Consequence: "),
    ("impact", "more detail would help"),
])
def test_blocking_requires_nonempty_materiality_assertions(field, value):
    candidate = reviews()
    candidate["00"]["findings"][0][field] = value
    with pytest.raises(ValueError, match="materiality assertions"):
        challenge.validate_materiality(candidate)


def test_materiality_preserves_minor_and_valid_blocking():
    challenge.validate_materiality(reviews())
    candidate = reviews()
    candidate["00"]["findings"] = [{"finding_id": "F001", "severity": "Minor"}]
    challenge.validate_materiality(candidate)


@pytest.mark.parametrize("decision, permitted", [
    ("ACCEPT", False), ("PARTIAL_ACCEPT", True), ("CHALLENGE", True),
])
def test_creator_responses_bind_actual_review_target(decision, permitted):
    output = json.dumps({"responses": [response(decision)]})
    prior = bundle()
    result = challenge.correction_responses(output, prior)
    assert result[0]["review_seq"] == 4
    assert result[0]["target"] == prior["00"]["target"]
    assert result[0]["original_severity"] == "Moderate"
    assert challenge.permits_unchanged_review(result) is permitted


@pytest.mark.parametrize("items", [
    [], [response(), response()],
    [{**response(), "finding_id": "F999"}],
    [{**response(), "artifact": "10"}],
    [{**response(), "decision": "DROP"}],
    [{**response(), "reason": " "}],
    [{**response(), "target": {"blob_sha": "forged"}}],
])
def test_creator_response_invalid_references_and_missing_items(items):
    with pytest.raises(ValueError):
        challenge.correction_responses(json.dumps({"responses": items}), bundle())


def test_reconciliation_upheld_preserves_frozen_candidate():
    independent = reviews()
    original = copy.deepcopy(independent)
    objections = challenge.correction_responses(json.dumps({"responses": [response()]}), bundle())
    final, record = challenge.apply_reconciliation(json.dumps(adjudication()), independent, objections)
    assert final == original
    assert independent == original
    assert record["challenge_outcomes"][0]["outcome"] == "UPHELD"


@pytest.mark.parametrize("outcome,ref", [
    ("UNRESOLVED", None), ("UPHELD", "00:F999"), ("UPHELD", None),
    ("REVISED", None), ("WITHDRAWN", "00:F001"),
])
def test_invalid_or_unresolved_adjudication_fails_closed(outcome, ref):
    objections = challenge.correction_responses(json.dumps({"responses": [response()]}), bundle())
    body = adjudication()
    body["challenge_outcomes"][0].update(outcome=outcome, final_ref=ref)
    with pytest.raises(ValueError):
        challenge.apply_reconciliation(json.dumps(body), reviews(), objections)


def test_withdrawn_and_revised_objections_are_explicit():
    objections = challenge.correction_responses(json.dumps({"responses": [response()]}), bundle())
    body = adjudication(review_changes={"00": {"findings": []}})
    body["challenge_outcomes"][0].update(outcome="WITHDRAWN", final_ref=None)
    final, _ = challenge.apply_reconciliation(json.dumps(body), reviews(), objections)
    assert final["00"]["findings"] == []
    body["review_changes"]["00"]["findings"] = [finding("Minor")]
    body["challenge_outcomes"][0].update(outcome="REVISED", final_ref="00:F001")
    final, _ = challenge.apply_reconciliation(json.dumps(body), reviews(), objections)
    assert final["00"]["findings"][0]["severity"] == "Minor"


@pytest.mark.parametrize("field", ["blind_decode", "probes", "coverage_audit"])
def test_reconciliation_cannot_change_blind_fields(field):
    independent = reviews()
    changed = copy.deepcopy(independent["10"])
    reconstruction = changed["reconstruction"]
    if field == "blind_decode":
        reconstruction[field] = "different narrative"
    elif field == "probes":
        reconstruction[field][0]["blind"] = "changed"
    else:
        reconstruction[field][0]["blind_reconstruction"] = "changed"
    body = adjudication(review_changes={"10": changed}, challenge_outcomes=[])
    with pytest.raises(ValueError, match="fixed"):
        challenge.apply_reconciliation(json.dumps(body), independent, [])


def test_independent_stage_records_digest_and_responses(tmp_path, monkeypatch):
    monkeypatch.setattr(challenge.tempfile, "tempdir", str(tmp_path))
    independent = reviews()
    objections = challenge.correction_responses(json.dumps({"responses": [response()]}), bundle())
    cycle = {"entry_id": "0001", "review_seq": 5}
    path = challenge.stage_independent(cycle, independent, objections)
    record = json.loads(path.read_text())
    assert record == {
        "cycle": cycle, "independent_reviews": independent,
        "independent_digest": challenge.digest(independent),
        "creator_responses": objections,
    }
