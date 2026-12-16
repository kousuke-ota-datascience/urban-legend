"""Codex CLI runtime adapter for Workflow 00.

Creator and Reviewer are isolated at the Codex thread/process boundary.

- Creator uses one persistent Codex thread and resumes it across correction turns.
- Every Reviewer cycle starts a fresh thread; only its validated phase-2 history
  reconciliation may resume that same isolated thread.
- Reviewer receives only a freeze-bound whitelist context and live web search, and
  runs in a read-only sandbox from a temporary empty Git repository.
- Authentication is forced to ChatGPT login so this runtime uses Codex/ChatGPT
  entitlement rather than an OpenAI API key.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from typing import Any, Mapping, Protocol
from uuid import uuid4

from src.orchestration.review_output import (
    omit_optional_nulls, review_response_schema,
    reconciliation_response_schema, omit_reconciliation_nulls,
)
from src.status_management.git_state import repository_root

ARTICLE_ROOT = Path(__file__).resolve().parents[2]
TUTORIAL_ROOT = ARTICLE_ROOT / "docs/10_each_lore/0000_tutorial"
WORKFLOW_10 = TUTORIAL_ROOT / "0000_workflow_10_each_lore_analysis.md"
WORKFLOW_20 = TUTORIAL_ROOT / "0000_workflow_20_review.md"
SCHEMA_ROOT = TUTORIAL_ROOT / "schemas"
TAXONOMY = ARTICLE_ROOT / "docs/00_research_overview/taxonomy_catalog.json"
CODING_RULES = ARTICLE_ROOT / "docs/00_research_overview/30_urban_legend_analysis_coding_rules.md"
THEORETICAL_DESIGN = ARTICLE_ROOT / "docs/00_research_overview/10_urban_legend_analysis_axes_theoretical_design.md"
PARENT_CHILD_CODE_SYSTEM = ARTICLE_ROOT / "docs/00_research_overview/20_urban_legend_parent_child_code_system.md"
SENSE_MAKING = ARTICLE_ROOT / "docs/00_research_overview/80_appendix/20_what_is_sense_making.md"
CODEX_CONFIG = ARTICLE_ROOT / "conf/orchestration/codex.toml"
DEFAULT_CODEX_TIMEOUT_SECONDS = 1200
LOGIN_TIMEOUT_SECONDS = 30

# Keep only known, entry-independent material in the reusable prompt prefix.
# Unrecognized fields stay in the dynamic suffix rather than risking early
# cache invalidation. The whitelist contents and JSON contract are unchanged.
REVIEWER_STATIC_CONTEXT_KEYS = (
    "context_contract",
    "workflow_20",
    "theoretical_design",
    "parent_child_code_system",
    "coding_rules",
    "taxonomy_catalog",
    "schemas",
    "sense_making",
)
CODEX_USAGE_FIELDS = (
    "input_tokens",
    "cached_input_tokens",
    "cache_write_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
)


class CodexCLIUnavailable(RuntimeError):
    """Raised when the Codex CLI executable is unavailable."""


class CodexCLIAuthError(RuntimeError):
    """Raised when Codex is not authenticated with ChatGPT."""


class CodexCLIExecutionError(RuntimeError):
    """Raised when codex exec fails or emits malformed output."""


class CodexCLITimeoutError(CodexCLIExecutionError):
    """Raised when a Codex CLI operation reaches its time limit."""


@dataclass
class RuntimeSession:
    role: str
    session_id: str
    thread_id: str | None = None
    review_workspace: tempfile.TemporaryDirectory | None = None
    reconciliation_started: bool = False

    def close(self) -> None:
        if self.review_workspace is not None:
            self.review_workspace.cleanup()
            self.review_workspace = None


@dataclass(frozen=True)
class RuntimeResult:
    output: str


class OrchestrationRuntime(Protocol):
    def create_creator_session(self, entry_id: str) -> RuntimeSession: ...
    def create_reviewer_session(self, entry_id: str, review_seq: int) -> RuntimeSession: ...
    def run_creator(self, session: RuntimeSession, prompt: str) -> RuntimeResult: ...
    def run_reviewer(
        self,
        session: RuntimeSession,
        context: Mapping[str, Any],
        prompt: str,
    ) -> RuntimeResult: ...
    def run_reconciliation(
        self, session: RuntimeSession, schemas: Mapping[str, Any], prompt: str,
    ) -> RuntimeResult: ...


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _run_git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "git " + " ".join(args) + " failed: " + proc.stderr.strip()
        )
    return proc.stdout


def _frozen_file(repo: Path, commit_sha: str, blob_sha: str, path: str) -> str:
    """Read exactly the blob that was frozen by review_writer.prepare."""
    actual = _run_git(repo, "rev-parse", f"{commit_sha}:{path}").strip()
    if actual != blob_sha:
        raise RuntimeError(
            f"frozen target mismatch for {path}: expected blob={blob_sha}, actual={actual}"
        )
    return _run_git(repo, "show", f"{commit_sha}:{path}")


def build_reviewer_context(
    entry_id: str,
    cycle: Mapping[str, Any],
) -> dict[str, Any]:
    """Build the only context that may cross the Reviewer boundary."""
    repo = repository_root()
    targets = cycle.get("targets")
    review_seq = cycle.get("review_seq")
    if not isinstance(targets, Mapping) or set(targets) != {"00", "10", "20"}:
        raise ValueError("cycle.targets must contain exactly 00, 10, 20")
    if not isinstance(review_seq, int) or review_seq < 1:
        raise ValueError("cycle.review_seq must be a positive integer")

    frozen: dict[str, Any] = {}
    for artifact in ("00", "10", "20"):
        raw = targets[artifact]
        if not isinstance(raw, Mapping):
            raise ValueError(f"cycle.targets.{artifact} must be an object")
        artifact_path = raw.get("artifact_path")
        commit_sha = raw.get("commit_sha")
        blob_sha = raw.get("blob_sha")
        if not all(isinstance(x, str) and x for x in (artifact_path, commit_sha, blob_sha)):
            raise ValueError(f"cycle.targets.{artifact} is incomplete")
        payload = _frozen_file(repo, commit_sha, blob_sha, artifact_path)
        frozen[artifact] = {
            "target": {
                "artifact_path": artifact_path,
                "commit_sha": commit_sha,
                "blob_sha": blob_sha,
            },
            "canonical_json": json.loads(payload),
        }

    schemas = {
        path.name: json.loads(_read_text(path))
        for path in sorted(SCHEMA_ROOT.glob("*.json"))
    }
    return {
        "entry_id": entry_id,
        "review_seq": review_seq,
        "context_contract": {
            "source": "reviewer_whitelist",
            "creator_conversation_history": "FORBIDDEN",
            "creator_rationale": "FORBIDDEN",
            "creator_intermediate_notes": "FORBIDDEN",
            "mutable_working_tree_artifacts": "FORBIDDEN",
            "instruction": (
                "Reconstruct the Review independently from the frozen canonical target, "
                "Workflow 20, schemas, theoretical design, taxonomy/code system, "
                "coding rules, sense-making lens, and external evidence only."
            ),
        },
        "workflow_20": _read_text(WORKFLOW_20),
        "frozen_canonical": frozen,
        "schemas": schemas,
        "taxonomy_catalog": json.loads(_read_text(TAXONOMY)),
        "coding_rules": _read_text(CODING_RULES),
        "theoretical_design": _read_text(THEORETICAL_DESIGN),
        "parent_child_code_system": _read_text(PARENT_CHILD_CODE_SYSTEM),
        "sense_making": _read_text(SENSE_MAKING),
    }


def _serialize_reviewer_context(context: Mapping[str, Any]) -> str:
    """Preserve all whitelist fields while placing stable content first.

    Keep the existing flat JSON shape and deterministic nested key ordering.
    Do not sort the entire top-level mapping: dynamic keys would interrupt
    the shared prefix before all static specifications have been serialized.
    Cache reuse itself remains a Codex/backend concern.
    """
    static_keys = [key for key in REVIEWER_STATIC_CONTEXT_KEYS if key in context]
    dynamic_keys = sorted(set(context) - set(static_keys))
    return "{" + ", ".join(
        json.dumps(key, ensure_ascii=False)
        + ": "
        + json.dumps(context[key], ensure_ascii=False, sort_keys=True)
        for key in (*static_keys, *dynamic_keys)
    ) + "}"


def _reported_turn_usage(stdout: str) -> list[dict[str, int | None]]:
    """Read CLI-reported usage without estimating missing token counts.

    Retain individual completion events; do not sum potentially cumulative
    usage from resumed or multi-turn CLI invocations.
    """
    result: list[dict[str, int | None]] = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            # Telemetry must not change the existing output-validation path.
            continue
        if not isinstance(event, dict) or event.get("type") != "turn.completed":
            continue
        usage = event.get("usage")
        if not isinstance(usage, dict):
            continue
        result.append({
            key: value if type(value := usage.get(key)) is int and value >= 0 else None
            for key in CODEX_USAGE_FIELDS
        })
    return result


def _parse_codex_jsonl(stdout: str) -> tuple[str, str]:
    """Extract the thread id and final agent message from codex exec --json."""
    thread_id: str | None = None
    messages: list[str] = []

    for lineno, line in enumerate(stdout.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CodexCLIExecutionError(
                f"codex --json emitted invalid JSONL at line {lineno}: {exc}"
            ) from exc

        if event.get("type") == "thread.started":
            candidate = event.get("thread_id")
            if isinstance(candidate, str) and candidate:
                thread_id = candidate

        if event.get("type") == "item.completed":
            item = event.get("item")
            if isinstance(item, Mapping) and item.get("type") == "agent_message":
                text = item.get("text")
                if isinstance(text, str):
                    messages.append(text)

    if not thread_id:
        raise CodexCLIExecutionError("codex --json did not emit thread.started")
    if not messages:
        raise CodexCLIExecutionError("codex --json did not emit a final agent_message")
    return thread_id, messages[-1]


def _load_codex_config(path: Path) -> dict[str, Any]:
    """Load repository-owned role settings; fail explicitly on invalid configuration."""
    try:
        with path.open("rb") as stream:
            config = tomllib.load(stream)
    except (OSError, ValueError) as exc:
        raise CodexCLIExecutionError(f"Cannot load Codex config {path}: {exc}") from exc
    roles = {"creator", "reviewer"}
    fields = {"model", "reasoning_effort"}
    if set(config) - roles:
        raise CodexCLIExecutionError(f"Unknown Codex config section in {path}: {sorted(set(config) - roles)}")
    for role, settings in config.items():
        if not isinstance(settings, dict) or set(settings) - fields:
            raise CodexCLIExecutionError(f"Invalid Codex config section {role} in {path}")
        for key, value in settings.items():
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise CodexCLIExecutionError(f"Codex config {role}.{key} must be a non-empty string in {path}")
    return config


def _resolve_setting(
    explicit: str | None, env_name: str, configured: str | None
) -> tuple[str | None, str]:
    if explicit:
        return explicit, "constructor"
    if value := os.environ.get(env_name):
        return value, "environment"
    if configured is not None:
        return configured, "config_file"
    return None, "cli_config_unresolved"


class CodexCLIRuntime:
    """Production Workflow 00 runtime backed by the locally authenticated Codex CLI."""

    def __init__(
        self,
        *,
        binary: str | None = None,
        model: str | None = None,
        reasoning_effort: str | None = None,
        config_path: Path | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        configured = binary or os.environ.get("WORKFLOW_CODEX_BIN") or "codex"
        resolved = shutil.which(configured)
        if resolved is None:
            raise CodexCLIUnavailable(
                "Codex CLI is required. Install Codex, run 'codex login', "
                "then verify with 'codex login status'."
            )
        self.binary = resolved
        self.config_path = config_path if config_path is not None else CODEX_CONFIG
        config = _load_codex_config(self.config_path)
        # Resolve once per pipeline runtime, including before isolated Reviewer cwd.
        self._role_settings = {
            role: {
                "model": _resolve_setting(model, "WORKFLOW_CODEX_MODEL", config.get(role, {}).get("model")),
                "reasoning_effort": _resolve_setting(
                    reasoning_effort, "WORKFLOW_CODEX_REASONING_EFFORT",
                    config.get(role, {}).get("reasoning_effort"),
                ),
            }
            for role in ("creator", "reviewer")
        }
        value = timeout_seconds if timeout_seconds is not None else os.environ.get(
            "WORKFLOW_CODEX_TIMEOUT_SECONDS", DEFAULT_CODEX_TIMEOUT_SECONDS,
        )
        try:
            self.timeout_seconds = int(str(value))
            if self.timeout_seconds <= 0:
                raise ValueError
        except ValueError as exc:
            raise CodexCLIExecutionError(
                "WORKFLOW_CODEX_TIMEOUT_SECONDS must be a positive integer"
            ) from exc
        self._auth_checked = False

    def _ensure_chatgpt_login(self) -> None:
        if self._auth_checked:
            return
        try:
            proc = subprocess.run(
                [self.binary, "login", "status"],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=LOGIN_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise CodexCLITimeoutError(f"codex login status timed out after {LOGIN_TIMEOUT_SECONDS}s") from exc
        status = "\n".join(x for x in (proc.stdout.strip(), proc.stderr.strip()) if x)
        if proc.returncode != 0 or "Logged in using ChatGPT" not in status:
            raise CodexCLIAuthError(
                "Workflow 00 requires Codex CLI authenticated with ChatGPT "
                "(not an OpenAI API key). Run 'codex login' and then confirm "
                "'codex login status' prints 'Logged in using ChatGPT'. "
                f"Current status: {status or 'unknown'}"
            )
        self._auth_checked = True

    def _common_exec_args(
        self,
        *,
        role: str,
        sandbox_mode: str,
        approval_policy: str | None = None,
    ) -> list[str]:
        args = [
            self.binary,
            "exec",
            "--json",
            "-c",
            'forced_login_method="chatgpt"',
            "-c",
            'web_search="live"',
            "-c",
            f'sandbox_mode="{sandbox_mode}"',
        ]
        if approval_policy:
            args += ["-c", f'approval_policy="{approval_policy}"']
        model, _ = self._role_settings[role]["model"]
        effort, _ = self._role_settings[role]["reasoning_effort"]
        if model:
            args += ["--model", model]
        if effort:
            args += ["-c", "model_reasoning_effort=" + json.dumps(effort)]
        return args

    def _log_execution_settings(self, session: RuntimeSession) -> None:
        """Record resolved Workflow settings, never guess CLI-resolved defaults."""
        model, model_source = self._role_settings[session.role]["model"]
        effort, effort_source = self._role_settings[session.role]["reasoning_effort"]
        print(json.dumps({
            "event": "workflow_codex_execution_settings",
            "role": session.role,
            "session_id": session.session_id,
            "thread_id": session.thread_id,
            "model": model,
            "model_source": model_source,
            "model_reasoning_effort": effort,
            "reasoning_effort_source": effort_source,
            "config_path": str(self.config_path),
        }, ensure_ascii=False), file=sys.stderr, flush=True)

    def _invoke(
        self,
        args: list[str],
        prompt: str,
        *,
        cwd: Path,
        session: RuntimeSession | None = None,
    ) -> tuple[str, str]:
        started = time.monotonic()
        new_session = os.name == "posix"
        with subprocess.Popen(
            [*args, "-"],
            cwd=cwd,
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=new_session,
        ) as proc:
            try:
                stdout, stderr = proc.communicate(prompt, timeout=self.timeout_seconds)
            except subprocess.TimeoutExpired as exc:
                try:
                    if new_session:
                        os.killpg(proc.pid, signal.SIGKILL)
                    else:
                        proc.kill()
                except ProcessLookupError:
                    pass
                raise CodexCLITimeoutError(f"codex exec timed out after {self.timeout_seconds}s") from exc
        # Log only metadata and CLI-reported counts, never prompt/output text.
        # An empty list or null counter means usage was not reported, not zero.
        if session is not None:
            print(json.dumps({
                "event": "workflow_codex_usage",
                "role": session.role,
                "session_id": session.session_id,
                "resumed": session.thread_id is not None,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "returncode": proc.returncode,
                "turn_usage": _reported_turn_usage(stdout),
            }, ensure_ascii=False), file=sys.stderr, flush=True)
        if proc.returncode != 0:
            detail = stderr.strip() or stdout.strip()
            raise CodexCLIExecutionError(
                f"codex exec failed with exit code {proc.returncode}: {detail}"
            )
        return _parse_codex_jsonl(stdout)

    def create_creator_session(self, entry_id: str) -> RuntimeSession:
        self._ensure_chatgpt_login()
        return RuntimeSession(
            role="creator",
            session_id=f"workflow00:{entry_id}:creator:{uuid4().hex}",
        )

    def create_reviewer_session(self, entry_id: str, review_seq: int) -> RuntimeSession:
        self._ensure_chatgpt_login()
        return RuntimeSession(
            role="reviewer",
            session_id=f"workflow00:{entry_id}:review:{review_seq}:{uuid4().hex}",
        )

    def run_creator(self, session: RuntimeSession, prompt: str) -> RuntimeResult:
        if session.role != "creator":
            raise ValueError("run_creator requires a creator session")

        # Workflow 10 owns git commit/push. Codex workspace-write deliberately
        # protects .git, so the Creator needs full repository access for this
        # unattended orchestration. Run the pipeline only on its dedicated branch.
        args = self._common_exec_args(
            role=session.role,
            sandbox_mode="danger-full-access",
            approval_policy="never",
        )

        self._log_execution_settings(session)
        if session.thread_id is None:
            workflow_10 = _read_text(WORKFLOW_10)
            creator_prompt = f"""You are the Workflow 10 Creator.

Follow the repository's current Workflow 10 exactly:
{workflow_10}

Boundary rules:
- Work only as Workflow 10: research, generate/correct canonical 00/10/20,
  deterministic validation, canonical commit/push, and required Workflow 90 events.
- Do not execute Workflow 20 and do not write Review JSON.
- Use current external evidence and current schema/taxonomy/coding rules.
- Do not treat legacy artifacts or previous Review conclusions as semantic truth.
- Return control to Workflow 00 once the canonical chain is review-ready.

Current Workflow 00 task:
{prompt}
"""
            thread_id, output = self._invoke(args, creator_prompt, cwd=ARTICLE_ROOT, session=session)
            session.thread_id = thread_id
            return RuntimeResult(output)

        resume_args = [*args, "resume", session.thread_id]
        thread_id, output = self._invoke(resume_args, prompt, cwd=ARTICLE_ROOT, session=session)
        if thread_id != session.thread_id:
            raise CodexCLIExecutionError(
                "Creator resume returned a different thread id: "
                f"expected={session.thread_id}, actual={thread_id}"
            )
        return RuntimeResult(output)

    def run_reviewer(
        self,
        session: RuntimeSession,
        context: Mapping[str, Any],
        prompt: str,
    ) -> RuntimeResult:
        if session.role != "reviewer":
            raise ValueError("run_reviewer requires a reviewer session")
        if session.thread_id is not None:
            raise ValueError("Independent Reviewer phase requires a fresh thread")

        reviewer_prompt = f"""You are an independent Workflow 20 semantic Reviewer.

Isolation contract:
- You have no access to the Creator conversation and must not infer or request it.
- Use only the whitelist context embedded below plus live web search.
- Do not execute local shell commands or inspect paths outside the supplied context.
- Do not read the repository working tree and do not modify canonical artifacts.
- Reconstruct the Review independently from the frozen target.
- Apply Workflow 20 §8.0 materiality and layer-responsibility rules before creating any Finding, including Minor. Name the required judgment, evidence, and concrete impact if left unfixed. Do not require redundant bibliographic locators or immaterial detail in summary; preserve all required narrative meanings and uncertainties.
- Review all three frozen artifacts independently under the same scope and criteria. Do not expand research simply because this is a re-review; verify material omissions and counterevidence.
- Record nonblocking improvements or additional research in review_notes as `Research suggestion` only when useful. They do not change checks or Verdict. Keep audit evidence concise without omitting mandatory checks.
- Apply the supplied theoretical design, parent/child code system and coding rules as normative references in their respective roles; use the sense-making supplement only as a theoretical lens.

Return one JSON object only:
{{"reviews":{{"00":{{...}},"10":{{...}},"20":{{...}}}}}}

Each body must satisfy the supplied Review schemas and Workflow 20 semantics.
Do not include writer-managed fields: schema_version, entry_id, artifact,
review_seq, target, verdict. The deterministic review_writer derives/verifies them.
Use null for unused optional response fields. Required checks need their actual outcomes.

Whitelist context:
{_serialize_reviewer_context(context)}

Task:
{prompt}
"""

        args = self._common_exec_args(
            role=session.role,
            sandbox_mode="read-only",
            approval_policy="never",
        )
        schema = review_response_schema(context["schemas"])
        session.review_workspace = tempfile.TemporaryDirectory(prefix="workflow00-review-")
        try:
            review_cwd = Path(session.review_workspace.name)
            schema_path = review_cwd / "review-response.schema.json"
            schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
            args += ["--output-schema", str(schema_path)]
            # Older Codex CLI versions require execution from a Git repository.
            # An empty temporary repository keeps Reviewer process context
            # separate from the production working tree without relying on
            # version-specific --skip-git-repo-check/--ephemeral flags.
            git_init = subprocess.run(
                ["git", "init", "-q"],
                cwd=review_cwd,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            if git_init.returncode != 0:
                raise CodexCLIExecutionError(
                    "failed to initialize isolated Reviewer repository: "
                    + git_init.stderr.strip()
                )
            self._log_execution_settings(session)
            thread_id, output = self._invoke(args, reviewer_prompt, cwd=review_cwd, session=session)
            session.thread_id = thread_id
            try:
                body = json.loads(output)
            except json.JSONDecodeError as exc:
                raise CodexCLIExecutionError(
                    f"codex --output-schema emitted invalid JSON at line {exc.lineno}, column {exc.colno}"
                ) from exc
            return RuntimeResult(json.dumps(omit_optional_nulls(body, schema), ensure_ascii=False))
        except BaseException:
            session.close()
            raise

    def run_reconciliation(
        self, session: RuntimeSession, schemas: Mapping[str, Any], prompt: str,
    ) -> RuntimeResult:
        """One phase-2 turn, on the same isolated thread and workspace only."""
        if (session.role != "reviewer" or session.thread_id is None
                or session.review_workspace is None or session.reconciliation_started):
            raise ValueError("Reconciliation requires one completed independent Reviewer phase")
        session.reconciliation_started = True
        review_cwd = Path(session.review_workspace.name)
        schema = reconciliation_response_schema(schemas)
        schema_path = review_cwd / "reconciliation-response.schema.json"
        schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        args = self._common_exec_args(
            role=session.role, sandbox_mode="read-only", approval_policy="never",
        )
        args += ["--output-schema", str(schema_path), "resume", session.thread_id]
        self._log_execution_settings(session)
        thread_id, output = self._invoke(args, prompt, cwd=review_cwd, session=session)
        if thread_id != session.thread_id:
            raise CodexCLIExecutionError("Reconciliation returned a different thread id")
        try:
            body = json.loads(output)
            body = omit_reconciliation_nulls(body, schemas)
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
            raise CodexCLIExecutionError("Invalid reconciliation transport") from exc
        return RuntimeResult(json.dumps(body, ensure_ascii=False))

