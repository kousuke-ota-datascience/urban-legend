from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from src.orchestration import codex_cli
from src.orchestration.codex_cli import RuntimeResult, RuntimeSession
from src.orchestration import entry_pipeline as pipeline
from src.orchestration.review_output import omit_optional_nulls, review_response_schema
from src.reviewing.review_writer import RESERVED_FIELDS, SCHEMAS, SEMANTIC_GATE_CATEGORIES


def _git_snapshot(*, commit: str = "c1", blob: str = "b1"):
    return SimpleNamespace(
        repository_root=Path("."),
        artifacts={
            artifact: SimpleNamespace(
                exists=True,
                commit_sha=commit,
                blob_sha=blob,
            )
            for artifact in pipeline.ARTIFACTS
        },
    )


def _reviews(verdicts, *, seq=1, target_commit="c1", target_blob="b1"):
    facts = {}
    all_reviews = []
    for artifact in pipeline.ARTIFACTS:
        fact = SimpleNamespace(
            artifact=artifact,
            review_seq=seq,
            target_commit_sha=target_commit,
            target_blob_sha=target_blob,
            verdict=verdicts[artifact],
            review_path=Path(f"Review_{artifact}.json"),
        )
        facts[artifact] = fact
        all_reviews.append(fact)
    return SimpleNamespace(
        issues=(),
        all_reviews=tuple(all_reviews),
        latest=facts,
    )


def test_classify_complete_requires_exact_current_targets(monkeypatch):
    monkeypatch.setattr(pipeline, "load_entry_git_state", lambda _entry: _git_snapshot())
    monkeypatch.setattr(
        pipeline,
        "load_entry_review_state",
        lambda _entry: _reviews({a: "Pass" for a in pipeline.ARTIFACTS}),
    )
    monkeypatch.setattr(
        pipeline,
        "validate_entry",
        lambda *_args, **_kwargs: {"result": "PASS"},
    )
    monkeypatch.setattr(
        pipeline,
        "compare_commits",
        lambda left, right, **_kwargs: "exact" if left == right else "left_ancestor",
    )

    result = pipeline.classify_entry_state("0001")

    assert result.state == pipeline.COMPLETE
    assert result.validation_result == "PASS"
    assert set(result.review_target_relation.values()) == {"exact"}


@pytest.mark.parametrize(
    ("target_commit", "verdicts", "expected"),
    [
        ("c1", {"00": "Minor", "10": "Pass", "20": "Pass"}, pipeline.CORRECTION_REQUIRED),
        ("old", {"00": "Pass", "10": "Pass", "20": "Pass"}, pipeline.STALE_CURRENT),
        ("old", {"00": "Minor", "10": "Pass", "20": "Pass"}, pipeline.REVIEW_READY),
    ],
)
def test_classify_review_relation_states(
    monkeypatch,
    target_commit,
    verdicts,
    expected,
):
    monkeypatch.setattr(pipeline, "load_entry_git_state", lambda _entry: _git_snapshot())
    monkeypatch.setattr(
        pipeline,
        "load_entry_review_state",
        lambda _entry: _reviews(verdicts, target_commit=target_commit),
    )
    monkeypatch.setattr(
        pipeline,
        "validate_entry",
        lambda *_args, **_kwargs: {"result": "PASS"},
    )
    monkeypatch.setattr(
        pipeline,
        "compare_commits",
        lambda left, right, **_kwargs: "exact" if left == right else "left_ancestor",
    )

    result = pipeline.classify_entry_state("0001")
    assert result.state == expected


def test_reviewer_context_is_frozen_and_creator_context_is_absent(
    monkeypatch,
    tmp_path,
):
    workflow20 = tmp_path / "workflow20.md"
    workflow20.write_text("workflow-20", encoding="utf-8")
    taxonomy = tmp_path / "taxonomy.json"
    taxonomy.write_text('{"taxonomy":"current"}', encoding="utf-8")
    coding = tmp_path / "coding.md"
    coding.write_text("coding-rules", encoding="utf-8")
    schemas = tmp_path / "schemas"
    schemas.mkdir()
    (schemas / "review.schema.json").write_text(
        '{"type":"object"}',
        encoding="utf-8",
    )

    monkeypatch.setattr(codex_cli, "WORKFLOW_20", workflow20)
    monkeypatch.setattr(codex_cli, "TAXONOMY", taxonomy)
    monkeypatch.setattr(codex_cli, "CODING_RULES", coding)
    for constant, payload in (
        ("THEORETICAL_DESIGN", "theoretical-design"),
        ("PARENT_CHILD_CODE_SYSTEM", "parent-child-code-system"),
        ("SENSE_MAKING", "sense-making-lens"),
    ):
        path = tmp_path / f"{constant}.md"
        path.write_text(payload, encoding="utf-8")
        monkeypatch.setattr(codex_cli, constant, path)
    monkeypatch.setattr(codex_cli, "SCHEMA_ROOT", schemas)
    monkeypatch.setattr(codex_cli, "repository_root", lambda: tmp_path)

    calls = []

    def frozen(_repo, commit, blob, path):
        calls.append((commit, blob, path))
        return json.dumps({"artifact_path": path})

    monkeypatch.setattr(codex_cli, "_frozen_file", frozen)

    cycle = {
        "entry_id": "0001",
        "review_seq": 7,
        "targets": {
            artifact: {
                "artifact_path": f"canonical/{artifact}.json",
                "commit_sha": f"commit-{artifact}",
                "blob_sha": f"blob-{artifact}",
            }
            for artifact in ("00", "10", "20")
        },
    }

    context = codex_cli.build_reviewer_context("0001", cycle)

    assert len(calls) == 3
    assert set(context["frozen_canonical"]) == {"00", "10", "20"}
    assert context["theoretical_design"] == "theoretical-design"
    assert context["parent_child_code_system"] == "parent-child-code-system"
    assert context["sense_making"] == "sense-making-lens"
    assert context["context_contract"]["creator_conversation_history"] == "FORBIDDEN"
    assert context["context_contract"]["creator_rationale"] == "FORBIDDEN"
    assert context["context_contract"]["creator_intermediate_notes"] == "FORBIDDEN"
    serialized = json.dumps(context, ensure_ascii=False)
    assert "creator_session" not in serialized
    assert "creator_history" not in serialized


class _FakeRuntime:
    def __init__(self):
        self.reviewer_ids = []

    def create_creator_session(self, entry_id):
        return RuntimeSession("creator", f"creator:{entry_id}")

    def create_reviewer_session(self, entry_id, review_seq):
        session_id = f"reviewer:{entry_id}:{review_seq}:{len(self.reviewer_ids)}"
        self.reviewer_ids.append(session_id)
        return RuntimeSession("reviewer", session_id)

    def run_creator(self, session, prompt):
        return RuntimeResult("creator done")

    def run_reviewer(self, session, context, prompt):
        return RuntimeResult(
            json.dumps(
                {"reviews": {"00": {}, "10": {}, "20": {}}},
                ensure_ascii=False,
            )
        )


def test_each_review_cycle_gets_a_fresh_reviewer_session(monkeypatch):
    # Synthetic cycles isolate the existing fresh-session contract.
    monkeypatch.setattr(pipeline, "_load_review_reconciliation_history", lambda *_: [])
    counter = iter((1, 2))

    def prepare(_entry):
        seq = next(counter)
        return SimpleNamespace(
            review_seq=seq,
            to_dict=lambda seq=seq: {
                "entry_id": "0001",
                "review_seq": seq,
                "targets": {
                    a: {
                        "artifact_path": f"{a}.json",
                        "commit_sha": "a" * 40,
                        "blob_sha": "b" * 40,
                    }
                    for a in pipeline.ARTIFACTS
                },
            },
        )

    monkeypatch.setattr(pipeline, "prepare_review_cycle", prepare)
    monkeypatch.setattr(
        pipeline,
        "sync_controlplane",
        lambda *_args, **_kwargs: {"result": "PASS", "verified": True},
    )
    monkeypatch.setattr(
        pipeline,
        "build_reviewer_context",
        lambda entry, cycle: {"entry_id": entry, "review_seq": cycle["review_seq"]},
    )
    monkeypatch.setattr(
        pipeline,
        "write_review_cycle",
        lambda entry, cycle, reviews: {
            "entry_id": entry,
            "review_seq": cycle["review_seq"],
            "paths": {a: f"reviews/{a}.json" for a in pipeline.ARTIFACTS},
            "verdicts": {a: "Pass" for a in pipeline.ARTIFACTS},
        },
    )
    monkeypatch.setattr(pipeline, "_commit_review_cycle", lambda _written: "commit")

    runtime = _FakeRuntime()
    first = pipeline._run_review_cycle("0001", runtime)
    second = pipeline._run_review_cycle("0001", runtime)

    assert first["review_session_id"] != second["review_session_id"]
    assert runtime.reviewer_ids == [
        "reviewer:0001:1:0",
        "reviewer:0001:2:1",
    ]


class _RetryRuntime(_FakeRuntime):
    def __init__(self, outputs):
        super().__init__()
        self.outputs = iter(outputs)
        self.reviewer_threads = []

    def run_reviewer(self, session, context, prompt):
        assert session.thread_id is None
        session.thread_id = f"thread:{session.session_id}"
        self.reviewer_threads.append(session.thread_id)
        return RuntimeResult(next(self.outputs))


def _stub_review_cycle_dependencies(monkeypatch, *, write_review_cycle):
    monkeypatch.setattr(pipeline, "_load_review_reconciliation_history", lambda *_: [])
    monkeypatch.setattr(
        pipeline,
        "prepare_review_cycle",
        lambda _entry: SimpleNamespace(
            review_seq=7,
            to_dict=lambda: {
                "entry_id": "0001",
                "review_seq": 7,
                "targets": {
                    a: {
                        "artifact_path": f"{a}.json",
                        "commit_sha": "a" * 40,
                        "blob_sha": "b" * 40,
                    }
                    for a in pipeline.ARTIFACTS
                },
            },
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "sync_controlplane",
        lambda *_args, **_kwargs: {"result": "PASS", "verified": True},
    )
    monkeypatch.setattr(
        pipeline,
        "build_reviewer_context",
        lambda entry, cycle: {"entry_id": entry, "review_seq": cycle["review_seq"]},
    )
    monkeypatch.setattr(pipeline, "write_review_cycle", write_review_cycle)
    monkeypatch.setattr(pipeline, "_commit_review_cycle", lambda _written: "commit")


def _successful_write(entry, cycle, reviews):
    return {
        "entry_id": entry,
        "review_seq": cycle["review_seq"],
        "paths": {a: f"reviews/{a}.json" for a in pipeline.ARTIFACTS},
        "verdicts": {a: "Pass" for a in pipeline.ARTIFACTS},
    }


def test_review_retry_after_json_parse_failure_uses_fresh_reviewer(monkeypatch):
    _stub_review_cycle_dependencies(
        monkeypatch,
        write_review_cycle=_successful_write,
    )
    valid = json.dumps(
        {"reviews": {"00": {}, "10": {}, "20": {}}},
        ensure_ascii=False,
    )
    runtime = _RetryRuntime(["not-json", valid])

    result = pipeline._run_review_cycle("0001", runtime)

    assert result["review_session_id"] == runtime.reviewer_ids[1]
    assert runtime.reviewer_ids == [
        "reviewer:0001:7:0",
        "reviewer:0001:7:1",
    ]
    assert len(set(runtime.reviewer_threads)) == 2


def test_review_retry_after_writer_value_error_uses_fresh_reviewer(monkeypatch):
    calls = 0

    def flaky_write(entry, cycle, reviews):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("schema validation failed")
        return _successful_write(entry, cycle, reviews)

    _stub_review_cycle_dependencies(
        monkeypatch,
        write_review_cycle=flaky_write,
    )
    valid = json.dumps(
        {"reviews": {"00": {}, "10": {}, "20": {}}},
        ensure_ascii=False,
    )
    runtime = _RetryRuntime([valid, valid])

    result = pipeline._run_review_cycle("0001", runtime)

    assert calls == 2
    assert result["review_session_id"] == runtime.reviewer_ids[1]
    assert runtime.reviewer_ids == [
        "reviewer:0001:7:0",
        "reviewer:0001:7:1",
    ]
    assert len(set(runtime.reviewer_threads)) == 2


def test_saved_review_is_not_retried_after_commit_failure(monkeypatch):
    _stub_review_cycle_dependencies(monkeypatch, write_review_cycle=_successful_write)

    def fail(_written):
        raise ValueError("commit failed after saving")

    monkeypatch.setattr(pipeline, "_commit_review_cycle", fail)
    runtime = _RetryRuntime(['{"reviews":{"00":{},"10":{},"20":{}}}'])
    with pytest.raises(ValueError, match="commit failed after saving"):
        pipeline._run_review_cycle("0001", runtime)
    assert len(runtime.reviewer_threads) == 1



def _candidate_bodies(*, reconciled=False, blind="independent narrative"):
    bodies = {
        a: {"findings": [], **({"review_notes": "History reconciliation: no conflict"}
                              if reconciled else {})}
        for a in pipeline.ARTIFACTS
    }
    bodies["10"]["reconstruction"] = {"blind_decode": blind}
    return bodies


def test_reconciliation_only_after_independent_review_and_before_save(monkeypatch):
    events = []
    initial = _candidate_bodies()
    initial["00"]["findings"] = [{"finding_id": "F001", "severity": "Minor"}]
    final = _candidate_bodies(reconciled=True)
    final["00"]["review_notes"] = "History reconciliation: F001 optional comparison, no material loss"
    history = [{"review_seq": 6, "artifact": "00", "verdict": "Pass",
                "review_notes": "Research suggestion: comparison"}]

    def write(entry, cycle, reviews):
        events.append("write")
        assert reviews == final
        return _successful_write(entry, cycle, reviews)

    _stub_review_cycle_dependencies(monkeypatch, write_review_cycle=write)

    def load_history(entry, seq):
        assert events == ["independent"]
        assert (entry, seq) == ("0001", 7)
        events.append("history")
        return history

    monkeypatch.setattr(pipeline, "_load_review_reconciliation_history", load_history)

    class Runtime(_FakeRuntime):
        def run_reviewer(self, session, context, prompt):
            assert session.thread_id is None
            if "reconciliation" not in context:
                assert events == []
                events.append("independent")
                return RuntimeResult(json.dumps({"reviews": initial}))
            assert events == ["independent", "history"]
            assert context["reconciliation"]["independent_reviews"] == initial
            assert context["reconciliation"]["prior_review_facts"] == history
            events.append("reconcile")
            return RuntimeResult(json.dumps({"reviews": final}))

    runtime = Runtime()
    pipeline._run_review_cycle("0001", runtime)
    assert events == ["independent", "history", "reconcile", "write"]
    assert len(set(runtime.reviewer_ids)) == 2


@pytest.mark.parametrize("invalid", ["blind", "notes", "changed_finding"])
def test_reconciliation_cannot_change_blind_decode_or_omit_audit_reason(monkeypatch, invalid):
    monkeypatch.setattr(pipeline, "_load_review_reconciliation_history", lambda *_: [{"review_seq": 6}])
    initial = _candidate_bodies()
    final = _candidate_bodies(reconciled=True)
    if invalid == "blind":
        final["10"]["reconstruction"]["blind_decode"] = "changed"
        message = "changed the independent Blind Decode"
    elif invalid == "notes":
        final["00"].pop("review_notes")
        message = "missing audit reason"
    else:
        initial["00"]["findings"] = [{"finding_id": "F001", "severity": "Minor"}]
        message = "missing changed Finding reference"
    runtime = _RetryRuntime([json.dumps({"reviews": final})])
    with pytest.raises(ValueError, match=message):
        pipeline._reconcile_review_candidates("0001", 7, runtime, {}, initial)


def test_first_review_does_not_read_history_or_create_reconciliation_session(monkeypatch):
    def forbidden(*_args):
        raise AssertionError("first cycle must not read Review history")
    monkeypatch.setattr(pipeline, "load_entry_review_state", forbidden)
    runtime = _FakeRuntime()
    initial = _candidate_bodies()
    assert pipeline._reconcile_review_candidates("0001", 1, runtime, {}, initial) is initial
    assert runtime.reviewer_ids == []


def test_review_cycle_limit_blocks_after_five(monkeypatch):
    classification = pipeline.EntryClassification(
        "0001",
        pipeline.REVIEW_READY,
        validation_result="PASS",
    )
    monkeypatch.setattr(
        pipeline,
        "sync_controlplane",
        lambda *_args, **_kwargs: {"result": "PASS", "verified": True},
    )
    monkeypatch.setattr(
        pipeline,
        "classify_entry_state",
        lambda _entry: classification,
    )
    calls = []
    monkeypatch.setattr(
        pipeline,
        "_run_review_cycle",
        lambda entry, runtime: calls.append(entry),
    )

    result = pipeline.run_entry_pipeline("0001", runtime=_FakeRuntime())

    assert result.result == "BLOCKED"
    assert result.reason_code == "MAX_REVIEW_CYCLES"
    assert result.review_cycles_created == pipeline.MAX_REVIEW_CYCLES_PER_RUN
    assert len(calls) == pipeline.MAX_REVIEW_CYCLES_PER_RUN


def test_complete_entry_is_idempotent_and_does_not_create_sessions(monkeypatch):
    classification = pipeline.EntryClassification(
        "0001",
        pipeline.COMPLETE,
        latest_review_seq=3,
        validation_result="PASS",
        review_verdicts={a: "Pass" for a in pipeline.ARTIFACTS},
        review_target_relation={a: "exact" for a in pipeline.ARTIFACTS},
    )
    monkeypatch.setattr(
        pipeline,
        "sync_controlplane",
        lambda *_args, **_kwargs: {"result": "PASS", "verified": True},
    )
    monkeypatch.setattr(
        pipeline,
        "classify_entry_state",
        lambda _entry: classification,
    )
    monkeypatch.setattr(
        pipeline,
        "validate_entry",
        lambda *_args, **_kwargs: {"result": "PASS"},
    )

    class NoSessionRuntime(_FakeRuntime):
        def create_creator_session(self, entry_id):
            raise AssertionError("COMPLETE entry must not create Creator session")

        def create_reviewer_session(self, entry_id, review_seq):
            raise AssertionError("COMPLETE entry must not create Reviewer session")

    result = pipeline.run_entry_pipeline("0001", runtime=NoSessionRuntime())

    assert result.result == "PASS"
    assert result.canonical_review_exact is True
    assert result.validation_pass is True
    assert result.control_plane_synchronized is True



def test_correction_prompt_preserves_scope_and_limits_research(monkeypatch):
    bundle = {"10": {"findings": [{"finding_id": "F-001"}]}}
    monkeypatch.setattr(pipeline, "_read_latest_nonpass_reviews", lambda _entry: bundle)
    classification = SimpleNamespace(state=pipeline.CORRECTION_REQUIRED)

    prompt = pipeline._creator_prompt("0001", classification)

    assert json.dumps(bundle, ensure_ascii=False, sort_keys=True) in prompt
    assert "frozen Review target" in prompt
    assert "not just variant IDs" in prompt
    assert "evidence-backed" in prompt
    assert "Group Findings by root defect" in prompt
    assert "Reuse verified evidence and rules" in prompt
    assert "downstream checks" in prompt
    assert "Do not run Workflow 20 and do not write Review JSON." in prompt


def test_reviewer_prompt_context_keeps_static_prefix_and_all_fields():
    static = {
        key: {"z": "原文", "a": key}
        for key in codex_cli.REVIEWER_STATIC_CONTEXT_KEYS
    }
    first = {
        "entry_id": "0001",
        "review_seq": 1,
        "frozen_canonical": {"00": {"blob": "a"}},
        **static,
        "future_dynamic_field": "old",
    }
    # Change entry, cycle, artifacts and input mapping insertion order.
    second = dict(reversed(list(first.items())))
    second.update(
        entry_id="0002",
        review_seq=2,
        frozen_canonical={"00": {"blob": "b"}},
        future_dynamic_field="new",
    )
    second["schemas"] = {"a": "schemas", "z": "原文"}
    first_text = codex_cli._serialize_reviewer_context(first)
    second_text = codex_cli._serialize_reviewer_context(second)
    assert json.loads(first_text) == first
    assert json.loads(second_text) == second
    boundary = ', "entry_id":'
    prefix = first_text.split(boundary, 1)[0]
    assert prefix == second_text.split(boundary, 1)[0]
    assert set(json.loads(prefix + "}")) == set(static)
    # A real revision to a normative document must change the prefix.
    second["workflow_20"] = "new rules"
    assert codex_cli._serialize_reviewer_context(second).split(boundary, 1)[0] != prefix


def test_reported_turn_usage_preserves_missing_fields_and_event_boundaries():
    stdout = "\n".join([
        '{"type":"thread.started","thread_id":"t"}',
        '{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":0,"output_tokens":8}}',
        '{"type":"turn.completed","usage":{"input_tokens":150,"cached_input_tokens":120,"cache_write_input_tokens":10,"output_tokens":12,"reasoning_output_tokens":4}}',
        '{"type":"turn.completed","usage":{"input_tokens":-1,"cached_input_tokens":true}}',
        '{"type":"turn.completed"}',
        'not valid JSON',
    ])
    usage = codex_cli._reported_turn_usage(stdout)
    assert len(usage) == 3
    assert usage[0] == {
        "input_tokens": 100,
        "cached_input_tokens": 0,
        "cache_write_input_tokens": None,
        "output_tokens": 8,
        "reasoning_output_tokens": None,
    }
    assert usage[1]["cached_input_tokens"] == 120
    assert usage[1]["reasoning_output_tokens"] == 4
    assert all(value is None for value in usage[2].values())
    assert codex_cli._reported_turn_usage("") == []


def test_codex_usage_logging_does_not_change_response(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    config = tmp_path / "codex.toml"
    config.write_text("", encoding="utf-8")
    runtime = codex_cli.CodexCLIRuntime(config_path=config)
    events = [
        {"type": "thread.started", "thread_id": "t"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "private output"}},
        {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 80}},
    ]
    code = "import sys; sys.stdin.read(); print(" + repr(
        "\n".join(json.dumps(event) for event in events)
    ) + ")"
    session = RuntimeSession("reviewer", "workflow00:0169:review:1:test")
    assert runtime._invoke(
        [sys.executable, "-c", code], "private prompt", cwd=tmp_path, session=session
    ) == ("t", "private output")
    log_text = capsys.readouterr().err
    log = json.loads(log_text)
    assert log["event"] == "workflow_codex_usage"
    assert log["session_id"] == session.session_id
    assert log["role"] == "reviewer"
    assert log["resumed"] is False
    assert log["returncode"] == 0
    assert log["elapsed_seconds"] >= 0
    assert log["turn_usage"][0]["cached_input_tokens"] == 80
    assert "private prompt" not in log_text
    assert "private output" not in log_text


def test_parse_codex_jsonl_extracts_thread_and_last_agent_message():
    stdout = "\n".join(
        [
            json.dumps({"type": "thread.started", "thread_id": "thread-1"}),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "text": "first"},
                }
            ),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "text": "final"},
                }
            ),
        ]
    )

    thread_id, output = codex_cli._parse_codex_jsonl(stdout)

    assert thread_id == "thread-1"
    assert output == "final"


def test_codex_creator_resumes_the_same_thread(monkeypatch, tmp_path):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    monkeypatch.delenv("WORKFLOW_CODEX_MODEL", raising=False)
    monkeypatch.delenv("WORKFLOW_CODEX_REASONING_EFFORT", raising=False)
    config = tmp_path / "codex.toml"
    config.write_text('[creator]\nmodel = "creator-model"\nreasoning_effort = "high"\n', encoding="utf-8")
    runtime = codex_cli.CodexCLIRuntime(config_path=config)
    monkeypatch.setattr(runtime, "_ensure_chatgpt_login", lambda: None)
    monkeypatch.setattr(codex_cli, "_read_text", lambda _path: "workflow-10")

    calls = []

    def invoke(args, prompt, *, cwd, session=None):
        calls.append((list(args), prompt, cwd))
        return "thread-creator", "done"

    monkeypatch.setattr(runtime, "_invoke", invoke)

    session = runtime.create_creator_session("0001")
    runtime.run_creator(session, "first task")
    runtime.run_creator(session, "correction task")

    assert session.thread_id == "thread-creator"
    assert 'sandbox_mode="danger-full-access"' in calls[0][0]
    assert 'web_search="live"' in calls[0][0]
    assert 'approval_policy="never"' in calls[0][0]
    assert "--search" not in calls[0][0]
    assert "--ask-for-approval" not in calls[0][0]
    assert "resume" not in calls[0][0]
    for args, _, _ in calls:
        assert args[args.index("--model") + 1] == "creator-model"
        assert 'model_reasoning_effort="high"' in args
    resume_index = calls[1][0].index("resume")
    assert calls[1][0][resume_index + 1] == "thread-creator"


def test_codex_reviewer_is_fresh_read_only_and_isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    monkeypatch.delenv("WORKFLOW_CODEX_MODEL", raising=False)
    monkeypatch.delenv("WORKFLOW_CODEX_REASONING_EFFORT", raising=False)
    config = tmp_path / "codex.toml"
    config.write_text(
        '[creator]\nmodel = "creator-model"\n'
        '[reviewer]\nmodel = "reviewer-model"\nreasoning_effort = "medium"\n',
        encoding="utf-8",
    )
    runtime = codex_cli.CodexCLIRuntime(config_path=config)
    monkeypatch.setattr(runtime, "_ensure_chatgpt_login", lambda: None)

    calls = []

    def invoke(args, prompt, *, cwd, session=None):
        calls.append((list(args), prompt, cwd))
        assert (cwd / ".git").exists()
        schema = json.loads(Path(args[args.index("--output-schema") + 1]).read_text())
        assert set(schema["properties"]["reviews"]["required"]) == {"00", "10", "20"}
        return "thread-review", '{"reviews":{"00":{},"10":{},"20":{}}}'

    monkeypatch.setattr(runtime, "_invoke", invoke)

    session = runtime.create_reviewer_session("0001", 4)
    result = runtime.run_reviewer(
        session,
        {"entry_id": "0001", "review_seq": 4, "schemas": _review_schemas()},
        "review this frozen cycle",
    )

    args, prompt, cwd = calls[0]
    assert result.output.startswith('{"reviews"')
    assert session.thread_id == "thread-review"
    assert 'sandbox_mode="read-only"' in args
    assert 'web_search="live"' in args
    assert 'approval_policy="never"' in args
    assert "--search" not in args
    assert "--ephemeral" not in args
    assert "--skip-git-repo-check" not in args
    assert "--ignore-user-config" not in args
    assert "--ignore-rules" not in args
    assert "--ask-for-approval" not in args
    assert "resume" not in args
    assert cwd != codex_cli.ARTICLE_ROOT
    assert args[args.index("--model") + 1] == "reviewer-model"
    assert 'model_reasoning_effort="medium"' in args
    assert "Creator conversation" in prompt
    serialized = prompt.split("Whitelist context:\n", 1)[1].split("\n\nTask:", 1)[0]
    assert json.loads(serialized) == {
        "entry_id": "0001", "review_seq": 4, "schemas": _review_schemas()
    }
    assert serialized.index('"schemas"') < serialized.index('"entry_id"')

    monkeypatch.setattr(runtime, "_invoke", lambda *_args, **_kwargs: ("thread-invalid", '{"reviews":'))
    invalid = runtime.create_reviewer_session("0001", 4)
    with pytest.raises(codex_cli.CodexCLIExecutionError, match="emitted invalid JSON"):
        runtime.run_reviewer(invalid, {"schemas": _review_schemas()}, "review this frozen cycle")


def _review_schemas():
    return {p.name: json.loads(p.read_text()) for p in codex_cli.SCHEMA_ROOT.glob("review*.json")}


def test_structured_review_preserves_canonical_review_bodies():
    schema = review_response_schema(_review_schemas())
    validator = Draft202012Validator(schema)
    validator.check_schema(schema)
    reviews = {}
    for artifact in SCHEMAS:
        path = codex_cli.ARTICLE_ROOT / f"reviews/10_each_lore/0179/Review_0179_{artifact}_013.json"
        reviews[artifact] = {k: v for k, v in json.loads(path.read_text()).items() if k not in RESERVED_FIELDS}

    def fill_optionals(value, shape):
        if "anyOf" in shape:
            return fill_optionals(value, shape["anyOf"][0]) if value is not None else None
        if shape["type"] == "object":
            return {name: fill_optionals(value[name], child) if name in value else None
                    for name, child in shape["properties"].items()}
        if shape["type"] == "array":
            return [fill_optionals(item, shape["items"]) for item in value]
        return value

    body = {"reviews": reviews}
    wire_body = fill_optionals(body, schema)
    validator.validate(wire_body)
    assert omit_optional_nulls(wire_body, schema) == body
    gate, _ = SEMANTIC_GATE_CATEGORIES["00"]
    wire_body["reviews"]["00"]["checks"][gate] = None
    assert not validator.is_valid(wire_body)
    assert omit_optional_nulls(wire_body, schema)["reviews"]["00"]["checks"][gate] is None


def test_codex_exec_timeout_stops_the_process(monkeypatch, tmp_path):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: sys.executable)
    runtime = codex_cli.CodexCLIRuntime(timeout_seconds=1)
    pidfile = tmp_path / "pid"
    code = "import os, time, pathlib; pathlib.Path('pid').write_text(str(os.getpid())); time.sleep(20)"
    with pytest.raises(codex_cli.CodexCLITimeoutError, match="timed out after 1s"):
        runtime._invoke([sys.executable, "-c", code], "", cwd=tmp_path)
    if os.name == "posix":
        with pytest.raises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)


def test_codex_runtime_rejects_non_chatgpt_login(monkeypatch):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")

    class Proc:
        returncode = 0
        stdout = ""
        stderr = "Logged in using an API key - sk-...redacted"

    monkeypatch.setattr(codex_cli.subprocess, "run", lambda *args, **kwargs: Proc())

    runtime = codex_cli.CodexCLIRuntime()

    with pytest.raises(codex_cli.CodexCLIAuthError, match="authenticated with ChatGPT"):
        runtime.create_creator_session("0001")



def test_resolve_push_remote_uses_single_non_origin_remote(monkeypatch, tmp_path):
    monkeypatch.delenv("WORKFLOW_GIT_REMOTE", raising=False)
    monkeypatch.setattr(
        pipeline,
        "_git",
        lambda _repo, *args: "0015_zenn" if args == ("remote",) else "",
    )
    monkeypatch.setattr(pipeline, "_git_optional", lambda _repo, *args: None)

    assert pipeline._resolve_push_remote(tmp_path) == "0015_zenn"


def test_resolve_push_remote_prefers_explicit_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKFLOW_GIT_REMOTE", "work")
    monkeypatch.setattr(
        pipeline,
        "_git",
        lambda _repo, *args: "origin\nwork" if args == ("remote",) else "",
    )

    assert pipeline._resolve_push_remote(tmp_path) == "work"


def test_resolve_push_remote_uses_tracking_remote(monkeypatch, tmp_path):
    monkeypatch.delenv("WORKFLOW_GIT_REMOTE", raising=False)
    monkeypatch.setattr(
        pipeline,
        "_git",
        lambda _repo, *args: "origin\n0015_zenn" if args == ("remote",) else "",
    )

    def optional(_repo, *args):
        if args == ("branch", "--show-current"):
            return "workflow/0025"
        if args == ("config", "--get", "branch.workflow/0025.remote"):
            return "0015_zenn"
        return None

    monkeypatch.setattr(pipeline, "_git_optional", optional)

    assert pipeline._resolve_push_remote(tmp_path) == "0015_zenn"


def test_resolve_push_remote_requires_override_when_ambiguous(monkeypatch, tmp_path):
    monkeypatch.delenv("WORKFLOW_GIT_REMOTE", raising=False)
    monkeypatch.setattr(
        pipeline,
        "_git",
        lambda _repo, *args: "alpha\nbeta" if args == ("remote",) else "",
    )
    monkeypatch.setattr(pipeline, "_git_optional", lambda _repo, *args: None)

    with pytest.raises(RuntimeError, match="WORKFLOW_GIT_REMOTE"):
        pipeline._resolve_push_remote(tmp_path)


def test_codex_explicit_execution_settings_and_logging(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    config = tmp_path / "codex.toml"
    config.write_text(
        '[creator]\nmodel = "creator-model"\nreasoning_effort = "high"\n'
        '[reviewer]\nmodel = "reviewer-model"\nreasoning_effort = "medium"\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("WORKFLOW_CODEX_MODEL", raising=False)
    monkeypatch.delenv("WORKFLOW_CODEX_REASONING_EFFORT", raising=False)

    def assert_settings(runtime, role, model, effort, model_source, effort_source):
        args = runtime._common_exec_args(role=role, sandbox_mode="read-only")
        if model is None:
            assert "--model" not in args
        else:
            assert args[args.index("--model") + 1] == model
        if effort is None:
            assert not any(x.startswith("model_reasoning_effort=") for x in args)
        else:
            assert f'model_reasoning_effort="{effort}"' in args
        runtime._log_execution_settings(RuntimeSession(role, f"session-{role}"))
        log = json.loads(capsys.readouterr().err)
        assert log["role"] == role
        assert log["session_id"] == f"session-{role}"
        assert log["model"] == model
        assert log["model_reasoning_effort"] == effort
        assert log["model_source"] == model_source
        assert log["reasoning_effort_source"] == effort_source
        assert log["config_path"] == str(config)

    runtime = codex_cli.CodexCLIRuntime(config_path=config)
    assert_settings(runtime, "creator", "creator-model", "high", "config_file", "config_file")
    assert_settings(runtime, "reviewer", "reviewer-model", "medium", "config_file", "config_file")

    monkeypatch.setenv("WORKFLOW_CODEX_MODEL", "env-model")
    monkeypatch.setenv("WORKFLOW_CODEX_REASONING_EFFORT", "low")
    runtime = codex_cli.CodexCLIRuntime(config_path=config, model="override-model")
    for role in ("creator", "reviewer"):
        assert_settings(runtime, role, "override-model", "low", "constructor", "environment")
    runtime = codex_cli.CodexCLIRuntime(config_path=config, reasoning_effort="high")
    for role in ("creator", "reviewer"):
        assert_settings(runtime, role, "env-model", "high", "environment", "constructor")

    monkeypatch.delenv("WORKFLOW_CODEX_MODEL")
    monkeypatch.delenv("WORKFLOW_CODEX_REASONING_EFFORT")
    config.write_text('[creator]\nmodel = "creator-model"\n[reviewer]\n', encoding="utf-8")
    runtime = codex_cli.CodexCLIRuntime(config_path=config)
    assert_settings(runtime, "creator", "creator-model", None, "config_file", "cli_config_unresolved")
    assert_settings(runtime, "reviewer", None, None, "cli_config_unresolved", "cli_config_unresolved")


@pytest.mark.parametrize("content", [
    "[creator",
    '[unknown]\nmodel = "x"\n',
    '[reviewer]\nmodle = "x"\n',
    '[reviewer]\nmodel = 42\n',
    '[reviewer]\nreasoning_effort = ""\n',
])
def test_codex_invalid_configuration_fails(monkeypatch, tmp_path, content):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    config = tmp_path / "codex.toml"
    config.write_text(content, encoding="utf-8")
    with pytest.raises(codex_cli.CodexCLIExecutionError, match="config"):
        codex_cli.CodexCLIRuntime(config_path=config)


def test_codex_missing_configuration_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(codex_cli.shutil, "which", lambda _binary: "/usr/bin/codex")
    with pytest.raises(codex_cli.CodexCLIExecutionError, match="Cannot load Codex config"):
        codex_cli.CodexCLIRuntime(config_path=tmp_path / "missing.toml")
