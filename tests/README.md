# P1-D deterministic fixture test suite

This directory contains the formal regression suite for the redesigned lore-entry workflow.

## Scope

- JSON Schema valid / invalid cases
- cross-artifact reference missing / duplicate cases
- taxonomy D01-D21 exact set, unknown code, wrong parent, wrong dimension, invalid status/code combination
- canonical Review read-side filename/payload, duplicate key, Schema-invalid, missing-target defensive handling
- Review write-side shared Seq, incomplete-cycle rejection, Verdict aggregation, managed-field protection, append-only writes
- control-plane reconciliation transitions, stale Review handling, divergence BLOCK, no-op/idempotency
- Notion control-plane duplicate/missing row, optimistic concurrency, post-update verification
- canonical JSON and Review JSON renderer non-mutation

## Run locally

From the `urban-legend` repository root, with `pytest` and `jsonschema` installed:

```bash
python -m pytest -q tests
```

With uv, run `uv run --with pytest --with jsonschema python -m pytest -q tests`.

External Notion and GitHub services are not called by the fixture suite. I/O boundaries are replaced with deterministic fixtures / monkeypatches; end-to-end integration remains P1-E.


## Summary meaning-preservation contract

`10_contents.summary` is tested through explicit salient-content coverage rather than a hand-picked keyword list.

- Workflow 10 selects semantically salient `content_units` first and records them in `summary.coverage_refs`.
- Schema requires at least one unique `coverage_ref`; `reference_validator.py` rejects dangling Content refs.
- Review 10 performs Blind Decode from `summary.narrative + summary.structure` before seeing the IDs, then audits every `coverage_ref` with `NONE / LOSS / CONFLICT`.
- `review_writer.py` requires the audit set to match `summary.coverage_refs` exactly for new-contract targets. Any LOSS/CONFLICT requires a Finding.
- Regression tests verify the selected-unit contract and retain targeted checks for previously observed failures, including 0179's brother motif-echo / identity terminal state and the narrator's final forbidden sighting.

This separates deterministic traceability from semantic judgment: Python ensures complete coverage bookkeeping; Review decides whether the summary actually preserves each salient meaning.


## Review materiality calibration (live, separate from deterministic tests)

The fixture suite checks the writer contract for already-classified outcomes. It does not prove that the LLM classifies a bibliographic locator versus a material narrative omission correctly.

For semantic calibration, use Entry 0081 as a case, not a normative rule:

- Freeze identical 00/10/20 blobs from workflow/0081 for baseline and candidate Review. Use isolated worktrees; keep the production entry and Review history unchanged. Run independent Reviewer sessions via the read-only runtime, without invoking review_writer or Workflow 90 for this comparison.
- Set the same supported model and reasoning effort for the compared roles in conf/orchestration/codex.toml. For baseline revisions without TOML support, use the equivalent explicit overrides WORKFLOW_CODEX_MODEL and WORKFLOW_CODEX_REASONING_EFFORT; these also remain available for temporary overrides. Record CLI version, target SHAs, workflow/runtime revision, session IDs, web-evidence access and requested settings from stderr. Repeat independent runs; record actual results rather than assuming convergence.
- Compare false positives (e.g. summary-only omission of a locator retained in Source), retention of genuine findings (trigger, consequence, material variant boundaries and uncertainty), and nonblocking suggestions. Include both positive and negative cases; independently adjudicate ambiguous findings.
- To evaluate correction/re-review cycle count and canonical size, use isolated test branches and a separate control plane or explicitly authorized test environment. Compare identical starting blobs and settings; record Findings, cycles, size by layer, and retained required semantic content. Never turn an upper-limit stop into Pass.
- The baseline Seq 003–008 history is descriptive, not a controlled comparison: its effective model/effort and changing inputs are not known.
