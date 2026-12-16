"""Versioned Review acceptance policy; independent of target/entry validation.

Only writer-validated v1.2 Reviews are eligible for Minor acceptance.
Historical Pass remains accepted under its historical contract. Historical
Minor requires fresh assessment; it is neither accepted nor a new-policy
mandatory correction. Callers must independently verify current targets.
"""
from __future__ import annotations

from collections.abc import Mapping

CURRENT_REVIEW_SCHEMA = "1.2"
BLOCKING = frozenset({"Moderate", "Major"})
LEGACY_SCHEMAS = frozenset({"1.0", "1.1"})


def _generation(review):
    return getattr(review, "schema_version", "1.1")


def review_is_accepted(review) -> bool:
    if _generation(review) == CURRENT_REVIEW_SCHEMA:
        return (
            review.verdict in {"Pass", "Minor"}
            and getattr(review, "quality_gate_pass", False) is True
        )
    return _generation(review) in LEGACY_SCHEMAS and review.verdict == "Pass"


def review_needs_reassessment(review) -> bool:
    return _generation(review) in LEGACY_SCHEMAS and review.verdict == "Minor"


def review_requires_correction(review) -> bool:
    return review.verdict in BLOCKING


def _status(obj, key):
    item = obj.get(key, {})
    return item.get("status") if isinstance(item, Mapping) else None


def validate_quality_contract(artifact: str, body: Mapping) -> bool:
    """Return whether explicit mandatory quality gates passed.

    Reject contradictions rather than rewriting Finding severities. This checks
    audit structure, not whether semantic judgments are factually correct.
    """
    checks = body["checks"]
    findings = body["findings"]
    blocking = [f for f in findings if f["severity"] in BLOCKING]
    categories = {f["category"] for f in blocking}
    failures = []

    def require_gate(name, status, allowed_categories, *, conditional=False):
        if status == "PASS" or (conditional and status == "NOT_APPLICABLE"):
            return
        if status != "FINDING":
            raise ValueError(f"mandatory gate {artifact}:{name} missing or invalid")
        if not categories.intersection(allowed_categories):
            raise ValueError(
                f"mandatory gate {artifact}:{name} requires a corresponding Moderate/Major Finding"
            )
        failures.append(name)

    if artifact == "00":
        key = "salient_evidence_completeness"
        require_gate(key, _status(checks, key), {key})
    elif artifact == "10":
        key = "salient_content_completeness"
        require_gate(key, _status(checks, key), {key})
        reconstruction = body["reconstruction"]
        reconstruction_categories = {
            "summary_reconstruction", "narrative_reconstruction", "structural_probe"
        }
        for key in ("summary_reconstruction", "structural_probe"):
            require_gate(key, _status(checks, key), reconstruction_categories)
        if "narrative_reconstruction" in checks:
            require_gate("narrative_reconstruction",
                         _status(checks, "narrative_reconstruction"),
                         reconstruction_categories)
        require_gate("reconstruction", reconstruction.get("verdict"),
                     reconstruction_categories)
        require_gate("analysis_invariance",
                     _status(reconstruction, "analysis_invariance"),
                     reconstruction_categories)
        for key in ("probes", "coverage_audit"):
            if any(row.get("difference") in {"LOSS", "CONFLICT"}
                   for row in reconstruction.get(key, ())):
                if reconstruction.get("verdict") != "FINDING":
                    raise ValueError(f"{key} LOSS/CONFLICT requires reconstruction FINDING")
                require_gate(key, "FINDING", reconstruction_categories)
    elif artifact == "20":
        for key in ("content_layer_bypass", "version_scope", "analysis_invariance",
                    "entry_classification"):
            require_gate(key, _status(checks, key), {key})
        for key in ("d12_d13_d15_causal_chain", "d18_scope_independent_x_evidence",
                    "d19_publicability_vs_national_distribution",
                    "d20_missing_info_vs_no_one_knows", "d21_reality_anchor",
                    "evidence_confidence_ceiling"):
            require_gate(key, _status(checks, key),
                         {"dimension_semantics", "causality", "semantic_traceability",
                          "status_reasoning", "version_scope"}, conditional=True)
        require_gate("sensemaking_reconstruction",
                     body["sensemaking_reconstruction"].get("status"),
                     {"dimension_semantics", "causality", "semantic_traceability",
                      "analysis_invariance", "content_layer_bypass", "version_scope"})
    else:
        raise ValueError(f"unknown Review artifact {artifact}")

    gate_category = {"00": "salient_evidence_completeness",
                     "10": "salient_content_completeness",
                     "20": "content_layer_bypass"}[artifact]
    if _status(checks, gate_category) == "PASS" and any(
        f["category"] == gate_category for f in findings
    ):
        raise ValueError(f"PASS {gate_category} conflicts with Finding")

    for f in findings:
        if f["severity"] == "Minor":
            for key in ("summary", "rationale", "impact", "fix_direction"):
                if not f[key].strip():
                    raise ValueError(f"Minor Finding requires nonblank {key}")

    # A check cannot report a defect while the overall Finding list is empty.
    if not findings and any(_status(checks, key) == "FINDING" for key in checks):
        raise ValueError("FINDING check requires a Finding")
    return not failures


def validate_current_review(artifact: str, payload: Mapping) -> bool:
    """Read/write contract for v1.2 facts, including deterministic aggregation."""
    rank = {"Minor": 1, "Moderate": 2, "Major": 3}
    findings = payload["findings"]
    ids = [f["finding_id"] for f in findings]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate Finding ID")
    expected = ("Pass", "Minor", "Moderate", "Major")[
        max((rank[f["severity"]] for f in findings), default=0)
    ]
    if payload["verdict"] != expected:
        raise ValueError("Review verdict does not match Finding severities")
    return validate_quality_contract(artifact, payload)
