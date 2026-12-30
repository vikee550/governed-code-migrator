"""Migrate one file, using the judge's feedback to retry up to 3 times.

    synthesize --> judge --> approved: done
        ^            |-----> attempts left: back to synthesize
        |____________|-----> no attempts left: escalate to a human

Usage: python -m src.graph sample_legacy_repo/legacy_billing.py
"""

import json
import sys
import tokenize
import uuid
from collections.abc import Callable, Iterable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import TypedDict

import ollama
from langgraph.graph import END, START, StateGraph

from src.agent import migrate_file
from src.judge import VerificationReport, file_hash, verify

MAX_ATTEMPTS = 3  # in total, including the first (ADR-003)
TEST_FILE_NAME = "test_legacy.py"
OUTPUT_FOLDER = Path("migrated")
REPORTS_FOLDER = Path("reports")

# Takes the file name, original code, last attempt and error. Returns new code.
CodeWriter = Callable[[str, str, str, str], str]


class Status(StrEnum):
    PENDING = "PENDING"
    SYNTHESIZING = "SYNTHESIZING"
    VERIFYING = "VERIFYING"
    APPROVED = "APPROVED"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


class MigrationState(TypedDict):
    """Everything known about one job (section 5.1 of the spec)."""

    job_id: str
    file_path: str
    dependencies: list[str]
    source_code: str
    candidate_code: str
    attempt_count: int
    max_retries: int
    verification_result: VerificationReport | None
    status: Status
    test_hash: str
    history: list[dict]


def build_graph(write_code: CodeWriter = migrate_file):
    """Connect the steps. Tests can pass a stand-in for the LLM."""

    def synthesize(state: MigrationState) -> dict:
        """Get the next version of the code from the LLM."""
        last_report = state["verification_result"]
        candidate = write_code(
            Path(state["file_path"]).name,
            state["source_code"],
            state["candidate_code"],
            last_report.stderr_trace if last_report else "",
        )
        return {
            "candidate_code": candidate,
            "attempt_count": state["attempt_count"] + 1,
            "status": Status.VERIFYING,
        }

    graph = StateGraph(MigrationState)
    graph.add_node("synthesize", synthesize)
    graph.add_node("judge", judge)
    graph.add_node("escalate", escalate)
    graph.add_edge(START, "synthesize")
    graph.add_edge("synthesize", "judge")
    graph.add_conditional_edges(
        "judge",
        lambda state: state["status"],
        {
            Status.APPROVED: END,
            Status.SYNTHESIZING: "synthesize",
            Status.HUMAN_REVIEW_REQUIRED: "escalate",
        },
    )
    graph.add_edge("escalate", END)
    return graph.compile()


def judge(state: MigrationState) -> dict:
    """Verify the latest code and decide what happens next."""
    path = Path(state["file_path"])
    test_file = path.parent / TEST_FILE_NAME
    dependencies = [Path(name) for name in state["dependencies"]]
    report = verify(path.name, state["candidate_code"], state["source_code"], test_file, dependencies)

    if file_hash(test_file) != state["test_hash"]:
        # A retry would be judged by tests that have changed (SEC-01).
        status = Status.HUMAN_REVIEW_REQUIRED
    elif report.passed:
        status = Status.APPROVED
    elif state["attempt_count"] < state["max_retries"]:
        status = Status.SYNTHESIZING
    else:
        status = Status.HUMAN_REVIEW_REQUIRED

    verdict = "passed" if report.passed else f"failed at {report.gate_failed}"
    print(f"{path.name}: attempt {state['attempt_count']} {verdict}")
    attempt = {
        "attempt": state["attempt_count"],
        **report.model_dump(mode="json"),
        "candidate_code": state["candidate_code"],
    }
    return {
        "verification_result": report,
        "status": status,
        "history": [*state["history"], attempt],
    }


def escalate(state: MigrationState) -> dict:
    """Save everything a human needs to finish the job by hand."""
    REPORTS_FOLDER.mkdir(exist_ok=True)
    path = REPORTS_FOLDER / f"{Path(state['file_path']).stem}_{state['job_id']}.json"
    test_file = Path(state["file_path"]).parent / TEST_FILE_NAME
    bundle = {
        "job_id": state["job_id"],
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "file_path": state["file_path"],
        "status": state["status"],
        "attempt_count": state["attempt_count"],
        "max_retries": state["max_retries"],
        "dependencies": state["dependencies"],
        "test_file_unchanged": file_hash(test_file) == state["test_hash"],
        "source_code": state["source_code"],
        "attempts": state["history"],
    }
    path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print(f"{Path(state['file_path']).name}: needs a human, report saved to {path}")
    return {}


def run_migration(
    file_path: Path,
    dependencies: Iterable[Path] = (),
    write_code: CodeWriter = migrate_file,
    max_attempts: int = MAX_ATTEMPTS,
) -> MigrationState:
    """Run the whole loop for one file and return the final state.

    dependencies are the already migrated files that this file needs.
    """
    if not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError(f"max_attempts must be 1 to {MAX_ATTEMPTS} (ADR-003)")
    with tokenize.open(file_path) as file:
        source_code = file.read()
    start = MigrationState(
        job_id=str(uuid.uuid4()),
        file_path=str(file_path),
        dependencies=[str(path) for path in dependencies],
        source_code=source_code,
        candidate_code="",
        attempt_count=0,
        max_retries=max_attempts,
        verification_result=None,
        status=Status.PENDING,
        test_hash=file_hash(file_path.parent / TEST_FILE_NAME),
        history=[],
    )
    return build_graph(write_code).invoke(start)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m src.graph <legacy_file.py>", file=sys.stderr)
        return 2
    file_path = Path(sys.argv[1])
    migrated = OUTPUT_FOLDER / file_path.resolve().parent.name
    dependencies = [path for path in sorted(migrated.glob("*.py")) if path.name != file_path.name]
    try:
        state = run_migration(file_path, dependencies)
    except (OSError, RuntimeError, ValueError, ollama.ResponseError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print(f"{file_path.name}: {state['status']} after {state['attempt_count']} attempt(s)")
    return 0 if state["status"] == Status.APPROVED else 1


if __name__ == "__main__":
    sys.exit(main())
