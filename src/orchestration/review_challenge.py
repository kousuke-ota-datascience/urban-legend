"""Deterministic transport and traceability for staged Workflow 20 review.

The model evaluates semantics; this module validates references and records
the independent candidate before history/challenges are disclosed. No model
or Creator can set the canonical Verdict directly.
"""
from __future__ import annotations

import hashlib
import json
import re
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

ARTIFACTS = ("00", "10", "20")
BLOCKING = {"Moderate", "Major"}
DECISIONS = {"ACCEPT", "PARTIAL_ACCEPT", "CHALLENGE"}
OUTCOMES = {"UPHELD", "REVISED", "WITHDRAWN", "RESOLVED_BY_CHANGE"}
META_LABELS = ("Requirement:", "Policy:", "Defect:", "Alternative:")
META_INSTRUCTION = (
    "For each Moderate/Major Finding use rationale labels Requirement: "
    "(exact applicable rule or required preservation purpose), Policy: "
    "(how it applies), Defect: (concrete supported nonconformance), "
    "Alternative: (why existing evidence/description or reasonable alternative "
    "cannot meet the requirement); use impact label Consequence: "
    "(specific mandatory meaning, judgment, comparison or support lost if unfixed). "
    "A new detail alone is not a consequence. Keep each concise. "
    "If no defect is established, do not create a Finding; if a real local "
    "defect has no material impact, use Minor. Do not downgrade unverified "
    "mandatory gates or genuine counterevidence."
)


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def parse_object(text: str) -> dict:
    match = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, re.DOTALL)
    data = json.loads(match.group(1) if match else text)
    if not isinstance(data, dict):
        raise ValueError("Expected one JSON object")
    return data


def _finding_index(reviews: Mapping) -> dict[tuple[str, str], dict]:
    if set(reviews) - set(ARTIFACTS):
        raise ValueError("Unknown Review artifact")
    index = {}
    for artifact, body in reviews.items():
        for finding in body.get("findings", []):
            key = (artifact, finding["finding_id"])
            if key in index:
                raise ValueError(f"Duplicate Finding reference: {key}")
            index[key] = finding
    return index


def validate_materiality(reviews: Mapping) -> None:
    """Validate presence of auditable assertions, not their semantic truth."""
    for key, finding in _finding_index(reviews).items():
        if finding.get("severity") not in BLOCKING:
            continue
        rationale = finding.get("rationale", "")
        impact = finding.get("impact", "")
        if not isinstance(rationale, str) or not isinstance(impact, str):
            raise ValueError(f"Missing materiality assertions for {key}")
        # Require nonempty sections in a stable order, not merely label tokens.
        pattern = r"\s*Requirement:\s*(.+?)\s*Policy:\s*(.+?)\s*Defect:\s*(.+?)\s*Alternative:\s*(.+)"
        sections = re.fullmatch(pattern, rationale, re.DOTALL)
        consequence = re.fullmatch(r"\s*Consequence:\s*(.+)", impact, re.DOTALL)
        if not sections or not all(_nonempty(x) for x in sections.groups()) or not consequence or not _nonempty(consequence.group(1)):
            raise ValueError(f"Missing materiality assertions for {key}")


def correction_responses(output: str, bundle: Mapping) -> list[dict]:
    """Bind the Creator's response to the actual prior Review, never its own SHA."""
    data = parse_object(output)
    if set(data) != {"responses"} or not isinstance(data["responses"], list):
        raise ValueError("Creator correction must return a responses array")
    expected = {key: f for key, f in _finding_index(bundle).items()
                if f.get("severity") in BLOCKING}
    seen = set()
    result = []
    for response in data["responses"]:
        if not isinstance(response, dict) or set(response) != {
            "artifact", "finding_id", "decision", "reason"
        }:
            raise ValueError("Invalid Creator response fields")
        artifact, finding_id = response["artifact"], response["finding_id"]
        if not isinstance(artifact, str) or not isinstance(finding_id, str):
            raise ValueError("Invalid Creator Finding reference")
        key = (artifact, finding_id)
        if key not in expected or key in seen:
            raise ValueError(f"Unknown or duplicate Creator Finding reference: {key}")
        if response["decision"] not in DECISIONS or not _nonempty(response["reason"]):
            raise ValueError(f"Invalid Creator response for {key}")
        seen.add(key)
        body = bundle[artifact]
        result.append({
            **response, "review_seq": body["review_seq"],
            "target": body["target"], "original_severity": expected[key]["severity"],
        })
    if seen != set(expected):
        raise ValueError("Creator must respond to every blocking Finding exactly once")
    return result


def permits_unchanged_review(responses: list[dict]) -> bool:
    # Do not invent a commit just to move a disputed, unchanged target to Review.
    return bool(responses) and all(r["decision"] != "ACCEPT" for r in responses)


def stage_independent(cycle: Mapping, independent: Mapping, responses: list[dict]) -> Path:
    """Persist a private, immutable-by-contract candidate before history disclosure.

    Retain the stage on failure for operator audit. The caller removes it only
    after the final Review and its audit are durably committed/pushed.
    """
    record = {
        "cycle": cycle,
        "independent_reviews": independent,
        "independent_digest": digest(independent),
        "creator_responses": responses,
    }
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", prefix="workflow20-independent-",
        suffix=".json", delete=False,
    ) as handle:
        json.dump(record, handle, ensure_ascii=False, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
        return Path(handle.name)


def history_context(snapshot: Any, before_seq: int) -> list[dict]:
    """Compact same-entry history. Called only after independent candidate freeze."""
    if snapshot.issues:
        raise ValueError("Unsafe Review history: " + ", ".join(snapshot.issues))
    result = []
    for fact in sorted(snapshot.all_reviews, key=lambda f: (f.review_seq, f.artifact)):
        if fact.review_seq >= before_seq:
            raise ValueError("Unexpected Review at or after prepared sequence")
        body = json.loads(fact.review_path.read_text(encoding="utf-8"))
        result.append({
            "review_seq": fact.review_seq, "artifact": fact.artifact,
            "schema_version": fact.schema_version, "target": body["target"],
            "verdict": fact.verdict, "findings": body["findings"],
            "checks": {k: v["status"] for k, v in body.get("checks", {}).items()},
        })
    return result


def reconciliation_prompt(history: list[dict], responses: list[dict], independent: Mapping) -> str:
    challenges = [r for r in responses if r["decision"] != "ACCEPT"]
    return (
        "Phase 2 only: your independent candidate is now frozen (SHA256 "
        + digest(independent) + "). Do not redo the independent audit. "
        "Compare prior Review history and scoped Creator objections against the "
        "frozen evidence, scope, current rules and your independent findings. "
        "Past results are not ground truth. For each artifact distinguish resolved, "
        "remaining, recurrent, new or reversed findings, and explain material "
        "changes, new evidence, changed rules or the concrete earlier error. For changed "
        "findings name the relevant prior cycle/artifact/Finding and current Finding "
        "or explain why it is withdrawn; IDs alone do not establish identity. "
        "A reasonable alternative alone is not blocking. Evaluate each objection "
        "on its evidence; neither Creator nor past Reviewer has veto power. "
        "Preserve the fixed Blind Decode exactly. Return only JSON: "
        '{"review_changes":{"00":{... optional full changed body ...}},'
        '"history_assessment":{"00":"reason","10":"reason","20":"reason"},'
        '"challenge_outcomes":[{"artifact":"00","finding_id":"F001",'
        '"outcome":"UPHELD|REVISED|WITHDRAWN|RESOLVED_BY_CHANGE|UNRESOLVED",'
        '"reason":"specific evidence and rule","final_ref":"00:F001 or null"}]}. '
        "Set unchanged artifacts to null in review_changes; the transport removes nulls. "
        "UPHELD means the original objection was rejected and requires a final "
        "blocking Finding reference; REVISED requires a final Finding reference "
        "and may change severity/scope. WITHDRAWN means the Finding is not "
        "required; RESOLVED_BY_CHANGE means the defect is fixed. Use null final_ref "
        "for these last two. Use UNRESOLVED if adjudication cannot safely be made; "
        "the pipeline will stop, not accept. Reference only actual final Finding IDs. "
        "Exactly one outcome per supplied objection. "
        + META_INSTRUCTION
        + "\nPrior Review history:\n" + json.dumps(history, ensure_ascii=False, sort_keys=True)
        + "\nCreator objections:\n" + json.dumps(challenges, ensure_ascii=False, sort_keys=True)
    )


def apply_reconciliation(output: str, independent: Mapping, responses: list[dict]) -> tuple[dict, dict]:
    data = parse_object(output)
    if set(data) != {"review_changes", "history_assessment", "challenge_outcomes"}:
        raise ValueError("Invalid reconciliation envelope")
    changes, assessments, outcomes = (
        data["review_changes"], data["history_assessment"], data["challenge_outcomes"]
    )
    if not isinstance(changes, dict) or set(changes) - set(ARTIFACTS):
        raise ValueError("Invalid reconciliation artifact set")
    if not isinstance(assessments, dict) or set(assessments) != set(ARTIFACTS) or not all(
        _nonempty(v) for v in assessments.values()
    ):
        raise ValueError("Missing artifact history assessment")
    final = dict(independent)
    for artifact, body in changes.items():
        if not isinstance(body, dict):
            raise ValueError("Changed Review body must be an object")
        if artifact == "10":
            before = independent["10"].get("reconstruction", {})
            after = body.get("reconstruction", {})
            # The independent blind decode is an immutable input to reconciliation.
            if before.get("blind_decode") != after.get("blind_decode"):
                raise ValueError("Reconciliation changed the fixed Blind Decode")
            for field, key, blind in (
                ("probes", "probe_id", "blind"),
                ("coverage_audit", "content_ref", "blind_reconstruction"),
            ):
                def blind_rows(reconstruction):
                    rows = reconstruction.get(field, [])
                    return {row[key]: row[blind] for row in rows}
                if blind_rows(before) != blind_rows(after):
                    raise ValueError(f"Reconciliation changed fixed blind {field}")
        final[artifact] = body
    expected = {(r["artifact"], r["finding_id"]) for r in responses
                if r["decision"] != "ACCEPT"}
    final_index = _finding_index(final)
    seen = set()
    if not isinstance(outcomes, list):
        raise ValueError("Invalid challenge outcomes")
    for outcome in outcomes:
        if not isinstance(outcome, dict) or set(outcome) != {
            "artifact", "finding_id", "outcome", "reason", "final_ref"
        }:
            raise ValueError("Invalid challenge outcome fields")
        key = (outcome["artifact"], outcome["finding_id"])
        if key not in expected or key in seen or not _nonempty(outcome["reason"]):
            raise ValueError(f"Unknown, duplicate or unsupported challenge outcome: {key}")
        status, ref = outcome["outcome"], outcome["final_ref"]
        if status not in OUTCOMES:
            raise ValueError(f"Unresolved or invalid challenge: {key}")
        if status in {"UPHELD", "REVISED"}:
            target = tuple(ref.split(":", 1)) if isinstance(ref, str) else ()
            if target not in final_index:
                raise ValueError(f"Challenge outcome lacks a final Finding: {key}")
            if status == "UPHELD" and final_index[target]["severity"] not in BLOCKING:
                raise ValueError(f"Upheld challenge must remain blocking: {key}")
        elif ref is not None:
            raise ValueError(f"Withdrawn/resolved challenge must have null final_ref: {key}")
        seen.add(key)
    if seen != expected:
        raise ValueError("Missing challenge outcomes")
    validate_materiality(final)
    return final, data
