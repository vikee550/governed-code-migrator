"""Migrate a folder of Python 2.7 files to Python 3.12.

Usage:
    python main.py sample_legacy_repo                 # up to 3 attempts per file
    python main.py sample_legacy_repo --single-shot   # 1 attempt, the baseline
"""

import argparse
import sys
import time
from pathlib import Path

import ollama

from src.agent import migrate_file
from src.analyzer import CircularImportError, build_dependency_graph, sort_by_dependency
from src.graph import (
    MAX_ATTEMPTS,
    OUTPUT_FOLDER,
    TEST_FILE_NAME,
    CodeWriter,
    MigrationState,
    Status,
    run_migration,
)
from src.judge import file_hash


def migrate_folder(
    folder: Path, max_attempts: int = MAX_ATTEMPTS, write_code: CodeWriter = migrate_file
) -> dict[str, MigrationState | None]:
    """Migrate every file in dependency order and return the final states.

    A file maps to None if it was skipped because a file it imports was not
    approved (OD-8).
    """
    # Step 1: analyzer.py decides the order.
    dependencies = build_dependency_graph(folder)
    order = sort_by_dependency(dependencies)
    test_file = folder / TEST_FILE_NAME
    if not order:
        raise ValueError(f"No Python files to migrate in {folder}")
    if not test_file.exists():
        raise FileNotFoundError(f"{test_file} is missing, so results could not be checked")
    print(f"Migrating {len(order)} files from {folder}, up to {max_attempts} attempt(s) each\n")

    test_hash = file_hash(test_file)
    results: dict[str, MigrationState | None] = {}
    approved: list[Path] = []
    for name in order:
        blockers = [d for d in dependencies[name] if not is_approved(results[d])]
        if blockers:
            print(f"{name}: skipped, needs {', '.join(blockers)}")
            results[name] = None
            save_code(folder, name, None)
            continue

        # Step 2: graph.py runs the loop, and saves a JSON report if it gives up.
        state = run_migration(folder / name, approved, write_code, max_attempts)
        results[name] = state

        # Step 3: save the code where the next files can import it.
        path = save_code(folder, name, state)
        if is_approved(state):
            approved.append(path)

        if file_hash(test_file) != test_hash:
            raise RuntimeError(f"{name} changed {test_file}, so the run was stopped (SEC-01)")
    return results


def is_approved(state: MigrationState | None) -> bool:
    return state is not None and state["status"] == Status.APPROVED


def save_code(folder: Path, name: str, state: MigrationState | None) -> Path | None:
    """Replace the file's earlier result. Rejected code goes in rejected/."""
    output = OUTPUT_FOLDER / folder.resolve().name
    rejected = output / "rejected"
    rejected.mkdir(parents=True, exist_ok=True)
    (output / name).unlink(missing_ok=True)
    (rejected / name).unlink(missing_ok=True)
    if state is None:
        return None
    path = (output if is_approved(state) else rejected) / name
    path.write_text(state["candidate_code"], encoding="utf-8")
    return path


def print_summary(results: dict[str, MigrationState | None], seconds: float) -> None:
    print("\nSummary")
    for name, state in results.items():
        status = state["status"] if state else "SKIPPED"
        attempts = state["attempt_count"] if state else 0
        print(f"  {name:<24} {status:<22} {attempts} attempt(s)")
    count = sum(is_approved(state) for state in results.values())
    print(f"\nApproved: {count} of {len(results)} in {seconds:.0f} s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate a folder of Python 2.7 files to Python 3.12.")
    parser.add_argument("folder", type=Path, help="folder with the legacy files and test_legacy.py")
    parser.add_argument("--single-shot", action="store_true", help="give each file 1 attempt (the baseline)")
    args = parser.parse_args()

    start = time.perf_counter()
    try:
        results = migrate_folder(args.folder, 1 if args.single_shot else MAX_ATTEMPTS)
    except (CircularImportError, OSError, RuntimeError, ValueError, ollama.ResponseError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print_summary(results, time.perf_counter() - start)
    return 0 if all(is_approved(state) for state in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
