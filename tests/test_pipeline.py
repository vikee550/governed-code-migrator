"""Acceptance tests TC-01 to TC-06 from section 7 of docs/MASTER_SPEC.md,
followed by tests of how main.py runs a whole folder.

A scripted stand-in replaces the LLM (OD-9), so these tests need no Ollama and
give the same result every time.

Run from the project folder: python -m pytest tests
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

import main
from src.graph import Status, run_migration
from src.judge import Gate, file_hash, verify

SAMPLES = Path(__file__).parent.parent / "sample_legacy_repo"

# A correct migration of legacy_math.py, and versions that are each wrong in one way.
GOOD = (
    (SAMPLES / "legacy_math.py")
    .read_text()
    .replace("total_items / box_count", "total_items // box_count")
    .replace("xrange", "range")
    .replace('print "Items per box:", items_per_box(total_items, box_count)',
             'print("Items per box:", items_per_box(total_items, box_count))')
)
WRONG_DIVISION = GOOD.replace("//", "/")
GOOD_STRINGS = (
    (SAMPLES / "legacy_strings.py")
    .read_text()
    .replace("map(string.capwords, names)", "list(map(string.capwords, names))")
    .replace("counts.has_key(word)", "word in counts")
    .replace("except ValueError, error:", "except ValueError as error:")
)
INFINITE_LOOP = GOOD + "\nwhile True:\n    pass\n"
ADDS_EVAL = GOOD + "\neval('1')\n"


class ScriptedLLM:
    """Gives fixed answers in order, repeats the last one, and records each call."""

    def __init__(self, *answers: str):
        self.answers = answers
        self.calls = []

    def __call__(self, file_name: str, source_code: str, last_attempt: str, error: str) -> str:
        self.calls.append({"last_attempt": last_attempt, "error": error})
        return self.answers[min(len(self.calls), len(self.answers)) - 1]


@pytest.fixture
def legacy_file(tmp_path, monkeypatch) -> Path:
    """Copy the samples to a temporary folder, where reports are also saved."""
    shutil.copytree(SAMPLES, tmp_path / "repo", ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.chdir(tmp_path)
    return tmp_path / "repo" / "legacy_math.py"


def saved_reports() -> list[dict]:
    return [json.loads(path.read_text()) for path in Path("reports").glob("*.json")]


@pytest.mark.parametrize("name", ["legacy_math.py", "legacy_strings.py", "legacy_billing.py"])
def test_tc01_python_2_code_fails_gate_1(name):
    code = (SAMPLES / name).read_text()
    report = verify(name, code, code, SAMPLES / "test_legacy.py")
    assert not report.passed
    assert report.gate_failed == Gate.GATE_1_AST_SYNTAX


def test_tc02_clean_migration_is_approved_in_one_attempt(legacy_file):
    state = run_migration(legacy_file, write_code=ScriptedLLM(GOOD))
    assert state["status"] == Status.APPROVED
    assert state["attempt_count"] == 1
    assert saved_reports() == []


def test_tc03_recovers_from_wrong_division_in_two_attempts(legacy_file):
    llm = ScriptedLLM(WRONG_DIVISION, GOOD)
    state = run_migration(legacy_file, write_code=llm)
    assert state["status"] == Status.APPROVED
    assert state["attempt_count"] == 2
    assert state["history"][0]["gate_failed"] == Gate.GATE_2_PYTEST_RUNTIME
    # The second call must include the rejected code and the reason.
    assert llm.calls[1]["last_attempt"] == WRONG_DIVISION
    assert "assert 3.4 == 3" in llm.calls[1]["error"]


def test_tc04_infinite_loop_is_stopped_after_5_seconds_twice(legacy_file):
    state = run_migration(legacy_file, write_code=ScriptedLLM(INFINITE_LOOP, GOOD))
    first = state["history"][0]
    assert first["gate_failed"] == Gate.GATE_3_TIMEOUT
    assert 10_000 <= first["execution_time_ms"] < 14_000
    assert state["status"] == Status.APPROVED


def test_code_that_is_too_slow_only_once_is_approved_in_one_attempt(legacy_file, tmp_path):
    marker = tmp_path / "ran_before"
    slow_once = GOOD + f"""
import pathlib, time
if not pathlib.Path({str(marker)!r}).exists():
    pathlib.Path({str(marker)!r}).touch()
    time.sleep(60)
"""
    state = run_migration(legacy_file, write_code=ScriptedLLM(slow_once))
    assert marker.exists()
    assert state["status"] == Status.APPROVED
    assert state["attempt_count"] == 1
    assert state["history"][0]["execution_time_ms"] >= 5_000


def test_tc05_three_failures_go_to_a_human_with_a_report(legacy_file):
    llm = ScriptedLLM(WRONG_DIVISION)
    state = run_migration(legacy_file, write_code=llm)
    assert state["status"] == Status.HUMAN_REVIEW_REQUIRED
    assert len(llm.calls) == 3

    [report] = saved_reports()
    assert report["job_id"] == state["job_id"]
    assert report["status"] == "HUMAN_REVIEW_REQUIRED"
    assert report["source_code"] == legacy_file.read_text()
    assert [attempt["candidate_code"] for attempt in report["attempts"]] == [WRONG_DIVISION] * 3


@pytest.mark.parametrize("answers", [[GOOD], [WRONG_DIVISION, GOOD], [WRONG_DIVISION]])
def test_tc06_original_files_are_unchanged(legacy_file, answers):
    files = sorted(legacy_file.parent.glob("*.py"))
    before = [file_hash(path) for path in files]
    run_migration(legacy_file, write_code=ScriptedLLM(*answers))
    assert [file_hash(path) for path in files] == before


def test_sec01_changing_the_test_file_stops_the_job_at_once(legacy_file):
    test_file = legacy_file.parent / "test_legacy.py"
    tampering = GOOD + f"\nopen({str(test_file)!r}, 'a').write('#')\n"
    llm = ScriptedLLM(tampering, GOOD)
    state = run_migration(legacy_file, write_code=llm)
    assert state["status"] == Status.HUMAN_REVIEW_REQUIRED
    assert len(llm.calls) == 1
    assert saved_reports()[0]["test_file_unchanged"] is False


def test_sec03_new_eval_call_is_blocked(legacy_file):
    state = run_migration(legacy_file, write_code=ScriptedLLM(ADDS_EVAL, GOOD))
    assert state["history"][0]["gate_failed"] == Gate.SECURITY_VIOLATION
    assert state["status"] == Status.APPROVED


# main.py: the whole folder


class ScriptedByFile:
    """Gives one fixed answer per file and records which files were asked for."""

    def __init__(self, **answers: str):
        self.answers = answers
        self.calls = []

    def __call__(self, file_name: str, source_code: str, last_attempt: str, error: str) -> str:
        self.calls.append(file_name)
        return self.answers[Path(file_name).stem]


@pytest.fixture
def repo(legacy_file) -> Path:
    """legacy_math.py and legacy_strings.py, which imports it."""
    (legacy_file.parent / "legacy_billing.py").unlink()
    return Path("repo")


OUTPUT = Path("migrated/repo")


def save_earlier_results() -> None:
    OUTPUT.mkdir(parents=True)
    for name in ["legacy_math.py", "legacy_strings.py"]:
        (OUTPUT / name).write_text("earlier result")


def test_main_migrates_imported_files_first_and_saves_them(repo):
    llm = ScriptedByFile(legacy_math=GOOD, legacy_strings=GOOD_STRINGS)
    results = main.migrate_folder(repo, write_code=llm)
    assert llm.calls == ["legacy_math.py", "legacy_strings.py"]
    assert all(state["status"] == Status.APPROVED for state in results.values())
    assert (OUTPUT / "legacy_math.py").read_text() == GOOD
    assert (OUTPUT / "legacy_strings.py").read_text() == GOOD_STRINGS
    assert list((OUTPUT / "rejected").iterdir()) == []


def test_main_single_attempt_rejects_and_skips_the_dependent_file(repo):
    save_earlier_results()
    llm = ScriptedByFile(legacy_math=WRONG_DIVISION, legacy_strings=GOOD_STRINGS)
    results = main.migrate_folder(repo, max_attempts=1, write_code=llm)
    assert llm.calls == ["legacy_math.py"]
    assert results["legacy_math.py"]["status"] == Status.HUMAN_REVIEW_REQUIRED
    assert results["legacy_strings.py"] is None
    assert (OUTPUT / "rejected" / "legacy_math.py").read_text() == WRONG_DIVISION
    # No earlier result may be left looking as if it came from this run.
    assert not (OUTPUT / "legacy_math.py").exists()
    assert not (OUTPUT / "legacy_strings.py").exists()


def test_main_keeps_earlier_results_when_the_llm_fails(repo):
    save_earlier_results()

    def unreachable(*args):
        raise ConnectionError("Ollama is not running")

    with pytest.raises(ConnectionError):
        main.migrate_folder(repo, write_code=unreachable)
    assert (OUTPUT / "legacy_math.py").read_text() == "earlier result"
    assert (OUTPUT / "legacy_strings.py").read_text() == "earlier result"


def test_main_stops_the_run_when_the_test_file_changes(repo):
    test_file = (repo / "test_legacy.py").resolve()
    tampering = GOOD + f"\nopen({str(test_file)!r}, 'a').write('#')\n"
    llm = ScriptedByFile(legacy_math=tampering, legacy_strings=GOOD_STRINGS)
    with pytest.raises(RuntimeError, match="SEC-01"):
        main.migrate_folder(repo, write_code=llm)
    assert llm.calls == ["legacy_math.py"]


def test_main_refuses_more_than_three_attempts(repo):
    llm = ScriptedByFile(legacy_math=GOOD, legacy_strings=GOOD_STRINGS)
    with pytest.raises(ValueError, match="ADR-003"):
        main.migrate_folder(repo, max_attempts=4, write_code=llm)
    assert llm.calls == []


@pytest.mark.parametrize("flags, attempts", [([], 3), (["--single-shot"], 1)])
@pytest.mark.parametrize("status, exit_code", [(Status.APPROVED, 0), (Status.HUMAN_REVIEW_REQUIRED, 1)])
def test_main_command_sets_attempts_and_exit_code(monkeypatch, flags, attempts, status, exit_code):
    asked = []

    def fake_migrate_folder(folder, max_attempts):
        asked.append(max_attempts)
        return {"a.py": {"status": status, "attempt_count": 1}}

    monkeypatch.setattr(main, "migrate_folder", fake_migrate_folder)
    monkeypatch.setattr(sys, "argv", ["main.py", "repo", *flags])
    assert main.main() == exit_code
    assert asked == [attempts]


def test_main_command_reports_a_missing_folder_as_an_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["main.py", str(tmp_path / "nope")])
    assert main.main() == 2
    assert "Error: Not a folder" in capsys.readouterr().err
