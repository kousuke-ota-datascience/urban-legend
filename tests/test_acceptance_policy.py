"""Review verdict is not workflow acceptance."""
import copy
from types import SimpleNamespace

import pytest

from src.reviewing.acceptance_policy import (
    review_is_accepted, review_needs_reassessment, review_requires_correction,
    validate_current_review,
)


@pytest.mark.parametrize("version,verdict,gate,expected", [
    ("1.0", "Pass", False, True),
    ("1.1", "Minor", True, False),
    ("1.2", "Pass", True, True),
    ("1.2", "Minor", True, True),
    ("1.2", "Pass", False, False),
    ("1.2", "Minor", False, False),
    ("1.2", "Moderate", True, False),
    ("1.2", "Major", True, False),
    ("unknown", "Pass", True, False),
])
def test_acceptance(version, verdict, gate, expected):
    fact = SimpleNamespace(schema_version=version, verdict=verdict, quality_gate_pass=gate)
    assert review_is_accepted(fact) is expected
    assert review_requires_correction(fact) is (verdict in {"Moderate", "Major"})
    assert review_needs_reassessment(fact) is (version == "1.1" and verdict == "Minor")


def finding(severity="Minor", category="source_assessment"):
    return dict(finding_id="F001", severity=severity, category=category,
                summary="Incorrect peripheral locator", rationale="Compared with source",
                impact="Required conclusions and evidence support remain unchanged",
                fix_direction="Correct locator")


def test_minor_preserved_and_gate_passes(review_bodies):
    body = copy.deepcopy(review_bodies["00"])
    body["findings"] = [finding()]
    body["checks"]["source_assessment"]["status"] = "FINDING"
    body["verdict"] = "Minor"
    assert validate_current_review("00", body)
    assert body["verdict"] == "Minor"
    assert body["findings"][0]["severity"] == "Minor"


@pytest.mark.parametrize("artifact,gate,category", [
    ("00", "salient_evidence_completeness", "salient_evidence_completeness"),
    ("10", "salient_content_completeness", "salient_content_completeness"),
    ("20", "content_layer_bypass", "content_layer_bypass"),
    ("20", "analysis_invariance", "analysis_invariance"),
])
def test_mandatory_gate_cannot_be_minor(review_bodies, artifact, gate, category):
    body = copy.deepcopy(review_bodies[artifact])
    body["checks"][gate]["status"] = "FINDING"
    body["findings"] = [finding(category=category)]
    body["verdict"] = "Minor"
    with pytest.raises(ValueError, match="Moderate/Major"):
        validate_current_review(artifact, body)
    body["findings"][0]["severity"] = "Moderate"
    body["verdict"] = "Moderate"
    assert not validate_current_review(artifact, body)


def test_reconstruction_loss_cannot_be_accepted(review_bodies):
    body = copy.deepcopy(review_bodies["10"])
    body["verdict"] = "Pass"
    body["reconstruction"]["coverage_audit"][0]["difference"] = "LOSS"
    with pytest.raises(ValueError, match="LOSS/CONFLICT"):
        validate_current_review("10", body)


def test_invalid_aggregate_rejected(review_bodies):
    body = copy.deepcopy(review_bodies["00"])
    body["findings"] = [finding()]
    body["verdict"] = "Pass"
    with pytest.raises(ValueError, match="verdict"):
        validate_current_review("00", body)
