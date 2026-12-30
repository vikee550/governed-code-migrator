"""Decide whether migrated code is correct, without using AI.

The checks run in this order and stop at the first failure:
  1. Gate 1: the code parses as Python 3.12.
  2. SEC-03: it adds no dangerous call that the original did not have.
  3. Gate 2: its tests pass within 5 seconds (SEC-02), with a second try after a
     timeout.
  4. SEC-01: the test file is unchanged after the run.

Usage: python -m src.judge <candidate.py> [folder with the original and tests]
"""

import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tokenize
import traceback
from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel

from src.analyzer import find_imports

REQUIRED_PYTHON = (3, 12)
TIMEOUT_SECONDS = 5
NO_EXIT_CODE = -1  # pytest did not run, or was stopped before it finished


class Gate(StrEnum):
    NONE = "NONE"
    GATE_1_AST_SYNTAX = "GATE_1_AST_SYNTAX"
    GATE_2_PYTEST_RUNTIME = "GATE_2_PYTEST_RUNTIME"
    GATE_3_TIMEOUT = "GATE_3_TIMEOUT"
    SECURITY_VIOLATION = "SECURITY_VIOLATION"


class VerificationReport(BaseModel):
    """The verdict on one attempt (section 5.2 of the spec)."""

    passed: bool
    gate_failed: Gate
    exit_code: int = NO_EXIT_CODE
    execution_time_ms: float = 0.0
    stderr_trace: str = ""


def verify(
    file_name: str,
    candidate_code: str,
    source_code: str,
    test_file: Path,
    dependency_files: Iterable[Path] = (),
) -> VerificationReport:
    """Run every check on the candidate and return the verdict.

    source_code is the original file. dependency_files are the already
    migrated files that the candidate imports.
    """
    if sys.version_info[:2] != REQUIRED_PYTHON:
        # Other versions accept different syntax, so Gate 1 could be wrong.
        raise RuntimeError(f"The judge needs Python 3.12, not {sys.version.split()[0]}")
    if file_name.startswith("test_"):
        raise ValueError(f"{file_name} is a test file and is never migrated (SEC-01)")

    start = time.perf_counter()
    report = (
        check_syntax(file_name, candidate_code)
        or check_dangerous_calls(candidate_code, source_code)
        or run_tests(file_name, candidate_code, test_file, dependency_files)
    )
    report.execution_time_ms = round((time.perf_counter() - start) * 1000, 1)
    return report


def check_syntax(file_name: str, code: str) -> VerificationReport | None:
    """Gate 1: return a failed report if the code does not parse, else None."""
    try:
        ast.parse(code, filename=file_name)
    except SyntaxError as error:
        trace = "".join(traceback.format_exception_only(error)).rstrip()
        return _failure(Gate.GATE_1_AST_SYNTAX, trace)
    return None


def check_dangerous_calls(candidate_code: str, source_code: str) -> VerificationReport | None:
    """SEC-03: return a failed report if the candidate adds a dangerous call."""
    added = _dangerous_calls_in_tree(ast.parse(candidate_code)) - _dangerous_calls_in_text(source_code)
    if added:
        trace = f"Not used in the original file: {', '.join(sorted(added))} (SEC-03)"
        return _failure(Gate.SECURITY_VIOLATION, trace)
    return None


def _dangerous_calls_in_tree(tree: ast.Module) -> set[str]:
    """Find os.system, subprocess and eval in code that Python 3 can parse."""
    found = set()
    for node in ast.walk(tree):
        match node:
            case ast.Name(id="eval"):
                found.add("eval")
            case ast.Attribute(value=ast.Name(id="os"), attr="system"):
                found.add("os.system")
            case ast.ImportFrom(module="os", names=names) if any(n.name == "system" for n in names):
                found.add("os.system")
            case ast.Import(names=names) if any(n.name == "subprocess" for n in names):
                found.add("subprocess")
            case ast.ImportFrom(module="subprocess"):
                found.add("subprocess")
    return found


def _dangerous_calls_in_text(source_code: str) -> set[str]:
    """Find the same calls in the original, which may be Python 2 (OD-2)."""
    code = "\n".join(line.split("#")[0] for line in source_code.splitlines())
    found = set()
    if re.search(r"(?<![\w.])eval\s*\(", code):
        found.add("eval")
    if re.search(r"\bos\.system\b|\bfrom\s+os\s+import\b.*\bsystem\b", code):
        found.add("os.system")
    if "subprocess" in find_imports(source_code):
        found.add("subprocess")
    return found


def run_tests(
    file_name: str, candidate_code: str, test_file: Path, dependency_files: Iterable[Path]
) -> VerificationReport:
    """Gate 2: run the file's tests, and once more if they time out (OD-15)."""
    dependency_files = tuple(dependency_files)  # may be needed twice
    report = _run_in_fresh_folder(file_name, candidate_code, test_file, dependency_files)
    if report.gate_failed == Gate.GATE_3_TIMEOUT:
        # Correct code can be too slow once, when the computer is busy.
        report = _run_in_fresh_folder(file_name, candidate_code, test_file, dependency_files)
    return report


def _run_in_fresh_folder(
    file_name: str, candidate_code: str, test_file: Path, dependency_files: Iterable[Path]
) -> VerificationReport:
    """Copy the files to a temporary folder, run the tests, then check SEC-01."""
    hash_before = file_hash(test_file)
    with tempfile.TemporaryDirectory(prefix="judge_") as folder:
        workspace = Path(folder)
        test_copy = workspace / test_file.name
        for path in (*dependency_files, test_file):
            shutil.copy(path, workspace)
        (workspace / file_name).write_text(candidate_code, encoding="utf-8")

        report = _run_pytest(workspace, f"{test_file.name}::{expected_test_class(file_name)}")

        if not hash_before == file_hash(test_file) == file_hash(test_copy):
            return _failure(Gate.SECURITY_VIOLATION, f"{test_file.name} changed during the run (SEC-01)")
    return report


def _run_pytest(workspace: Path, target: str) -> VerificationReport:
    """Run one test class in a separate process with a hard time limit."""
    # -B turns off Python's compiled-file cache, which can hold old code.
    command = [sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", target]
    try:
        result = subprocess.run(
            command,
            cwd=workspace,
            env={"PATH": os.defpath},  # hides API keys from the code being tested
            capture_output=True,
            text=True,
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        trace = f"Stopped after {TIMEOUT_SECONDS} seconds, twice in a row. Is there an infinite loop?"
        return _failure(Gate.GATE_3_TIMEOUT, trace)

    output = (result.stdout + result.stderr).strip()
    if result.returncode in (4, 5):  # pytest's codes for "no such test" and "no tests ran"
        raise ValueError(f"No tests found for {target}\n{output}")

    # Exit code 0 is not enough: os._exit(0) returns 0 without running any test.
    if result.returncode == 0 and re.search(r"\b\d+ passed\b", result.stdout):
        return VerificationReport(passed=True, gate_failed=Gate.NONE, exit_code=0)
    trace = output or "Python exited before any test ran"
    return _failure(Gate.GATE_2_PYTEST_RUNTIME, trace, result.returncode)


def expected_test_class(file_name: str) -> str:
    """Return the test class for a file: legacy_math.py -> TestLegacyMath."""
    return "Test" + "".join(word.capitalize() for word in Path(file_name).stem.split("_"))


def _failure(gate: Gate, trace: str, exit_code: int = NO_EXIT_CODE) -> VerificationReport:
    return VerificationReport(passed=False, gate_failed=gate, exit_code=exit_code, stderr_trace=trace)


def file_hash(path: Path) -> str:
    """Return the file's SHA-256 hash, or "missing" if it was deleted."""
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print("Usage: python -m src.judge <candidate.py> [original_folder]", file=sys.stderr)
        return 2
    candidate = Path(sys.argv[1])
    originals = Path(sys.argv[2]) if len(sys.argv) == 3 else candidate.parent
    siblings = [p for p in candidate.parent.glob("*.py") if not p.name.startswith("test_")]
    try:
        with tokenize.open(candidate) as new, tokenize.open(originals / candidate.name) as old:
            report = verify(candidate.name, new.read(), old.read(), originals / "test_legacy.py", siblings)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    verdict = "PASSED" if report.passed else f"FAILED at {report.gate_failed}"
    print(f"{candidate.name}: {verdict} ({report.execution_time_ms} ms)")
    if report.stderr_trace:
        print(report.stderr_trace)
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
