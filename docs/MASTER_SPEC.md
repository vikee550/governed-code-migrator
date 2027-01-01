# Governed Legacy Code Modernization Agent: Master Spec

Author: Vikee Kumar
Status: v1.1 released
Inspired by: SimplifyTransformer (SimplifyAI)

This is the single source of truth for the project. If the code and this document disagree, one of them has a bug. Changes to the requirements are made here first, then in the code.

## 1. Problem

Many companies still run Python 2.7 code that is risky to upgrade by hand. Asking a large language model (LLM) to rewrite it is fast, but the result can contain syntax errors or, worse, code that runs and quietly gives different answers.

## 2. Solution

A pipeline that upgrades Python 2.7 files to Python 3.12+ and checks its own work. It keeps two jobs strictly apart:

- **Writing code** is done by an LLM, which can be wrong.
- **Judging code** is done by ordinary Python tools (`ast` and `pytest`), which give the same verdict every time.

The LLM never decides whether its own output is correct.

## 3. Scope

**In scope**

- Migrating Python 2.7 source files to Python 3.12+, one file at a time, in dependency order
- Verifying each result against existing unit tests
- Retrying with error feedback, then escalating to a human
- A JSON audit report for jobs that need human review
- LLM access through Ollama (local, free), with the model chosen in `.env`

**Out of scope**

- LLMs that run on someone else's servers, such as Gemini (OD-14)
- Writing or changing unit tests
- Migrating other languages or frameworks
- Deploying migrated code

## 4. Architecture

```text
 legacy file
     |
     v
 analyzer.py    find imports, sort files so dependencies go first
     |
     v
 agent.py       LLM writes candidate code  <---------------+
     |                                                     |
     v                                                     |
 judge.py       Gate 1: does it parse?                     |
                Security: any new dangerous calls?         |
                Gate 2: do the tests pass within 5 s?      |
     |                                                     |
     +-- pass ------------------------> APPROVED           |
     |                                                     |
     +-- fail, attempts left --- error trace --------------+
     |
     +-- fail on attempt 3 -----------> HUMAN_REVIEW_REQUIRED
                                        + JSON report in reports/
```

`graph.py` controls this loop. `main.py` is the command-line entry point.

### Repository layout

```text
governed-code-migrator/
├── docs/
│   └── MASTER_SPEC.md       # This document
├── sample_legacy_repo/      # Python 2.7 samples and their read-only tests
│   ├── legacy_math.py
│   ├── legacy_strings.py
│   ├── legacy_billing.py
│   └── test_legacy.py
├── benchmark_repo/          # New Python 2.7 files for the Sprint 4 benchmark, and their tests
│   ├── stock_levels.py
│   ├── reorder_report.py
│   ├── price_list.py
│   ├── packing_queue.py
│   ├── shift_rota.py
│   ├── customer_codes.py
│   ├── settings_file.py
│   ├── web_links.py
│   ├── invoices.py
│   ├── stock_history.py
│   └── test_legacy.py
├── my_old_code/             # Small demo: one easy file and its tests
│   ├── shop.py
│   └── test_legacy.py
├── src/
│   ├── __init__.py
│   ├── analyzer.py          # Import scanner and dependency sorter
│   ├── judge.py             # Two-gate verifier
│   ├── agent.py             # LLM migration step
│   └── graph.py             # LangGraph retry loop
├── tests/
│   └── test_pipeline.py     # Acceptance tests TC-01 to TC-06
├── migrated/                # Generated Python 3 code, not in Git
├── reports/                 # Generated JSON audit logs
├── main.py                  # CLI and benchmark runner
├── .env.example             # Template for LLM_PROVIDER / OLLAMA_MODEL
├── .gitignore
├── requirements.txt
└── README.md
```

## 5. Data contracts

A data contract fixes the exact fields that modules pass to each other, so each module can be built and tested separately.

### 5.1 MigrationState

The full record of one migration job.

| Field | Type | Meaning |
|---|---|---|
| `job_id` | UUID | Unique ID for the job |
| `file_path` | str | File being migrated |
| `dependencies` | list | Already migrated files that this file needs |
| `source_code` | str | Original code; never modified |
| `candidate_code` | str | Latest version written by the LLM |
| `attempt_count` | int, 0 to 3 | Attempts used so far |
| `max_retries` | int, default 3 | Maximum attempts allowed. 1 in single-shot mode, never more than 3 |
| `verification_result` | VerificationReport | Latest verdict from the judge |
| `test_hash` | str | SHA-256 of the test file when the job started (SEC-01) |
| `history` | list | Every attempt, with its code and verdict |
| `status` | enum | See below |

| Status | Meaning |
|---|---|
| `PENDING` | Job created, not started |
| `SYNTHESIZING` | LLM is writing candidate code |
| `VERIFYING` | Judge is checking the candidate |
| `APPROVED` | All gates passed (final) |
| `HUMAN_REVIEW_REQUIRED` | All attempts failed, or the test file was changed (final) |

**How attempts are counted:** `max_retries = 3` means three attempts in total, including the first. It does not mean one attempt plus three retries.

### 5.2 VerificationReport

The judge's verdict on one attempt.

| Field | Type | Meaning |
|---|---|---|
| `passed` | bool | True only if every gate passed |
| `gate_failed` | enum | `NONE`, `GATE_1_AST_SYNTAX`, `GATE_2_PYTEST_RUNTIME`, `GATE_3_TIMEOUT` or `SECURITY_VIOLATION` |
| `exit_code` | int | Exit code of the pytest process, or -1 if pytest did not run or was stopped |
| `execution_time_ms` | float | Time taken by verification |
| `stderr_trace` | str | Error output, sent back to the LLM on a retry |

`GATE_3_TIMEOUT` is not a separate step. It is the result when the Gate 2 pytest run exceeds its time limit.

## 6. Governance and security rules

These rules are non-negotiable.

| ID | Rule | How it is enforced |
|---|---|---|
| SEC-01 | Unit tests are immutable | The LLM never gets write access to `test_*.py`. The judge compares each test file's SHA-256 hash before and after execution. |
| SEC-02 | No infinite loops | pytest runs in a subprocess with `timeout=5`. `subprocess.TimeoutExpired` is caught, and the tests are run once more with the same limit (OD-15). A second timeout is returned as `GATE_3_TIMEOUT`. |
| SEC-03 | No newly introduced dangerous calls | A static check blocks `os.system`, `subprocess` and `eval` unless the original file already used them. |
| ADR-003 | Bounded autonomy | After a failed third attempt, the job stops, locks as `HUMAN_REVIEW_REQUIRED` and saves a JSON diagnostic bundle in `reports/`. |

**Known limitation:** SEC-03 catches common cases, not every possible one, and a subprocess is not a full security sandbox. Only run this tool on code you trust.

## 7. Acceptance tests

The project is complete when all six pass. `tests/test_pipeline.py` checks them with a scripted stand-in for the LLM (OD-9). Run it from the project folder with `python -m pytest tests`.

| ID | Scenario | Expected result | Sprint |
|---|---|---|---|
| TC-01 | Unmigrated Python 2 file (`print "hi"`, `xrange`) | Fails at `GATE_1_AST_SYNTAX` | 1 |
| TC-02 | Clean migration on the first try | `APPROVED` in 1 attempt | 2 |
| TC-03 | `/` used where `//` is needed; pytest fails and the trace goes back to the LLM | `APPROVED` in 2 attempts | 3 |
| TC-04 | Candidate contains `while True:` | Stopped at 5.0 s, run once more and stopped again, then `GATE_3_TIMEOUT`; the host does not hang | 3 |
| TC-05 | Unsolvable dependency fails three attempts in a row | `HUMAN_REVIEW_REQUIRED` and a JSON audit log | 3 |
| TC-06 | Any pipeline run | Test file SHA-256 hashes are identical before and after | 3 |

**Why two gates are needed:** in TC-01 it is the `print` statement that fails Gate 1. `xrange(3)` and `n / 2` are both valid Python 3 syntax, so they pass Gate 1. Only running the tests in Gate 2 shows that `xrange` no longer exists and that `/` now returns a float.

## 8. Roadmap

| Sprint | Goal | Delivers |
|---|---|---|
| 1 | Deterministic foundation, no AI | Project setup, legacy samples, `analyzer.py`, `judge.py` |
| 2 | Single-shot AI baseline | `agent.py`, with no retry loop |
| 3 | Governed self-healing loop | `graph.py`, `main.py`, JSON audit reports |
| 4 | Benchmark and release | Sprint 2 vs. Sprint 3 results on 10+ legacy files, `README.md`, v1.0 |

The judge is built before the AI so that the first AI output can be measured by a tool already known to work.

## 9. Decisions

| ID | Question | Decision | Status |
|---|---|---|---|
| OD-1 | Python 3's `ast` cannot parse files containing Python 2 syntax such as `print "hi"`. How does `analyzer.py` read their imports? | Try `ast` first. If it raises `SyntaxError`, scan the text for import lines. | Decided in Step 1.3 |
| OD-2 | SEC-03 compares the candidate with the original, which `ast` may not be able to parse. How is the original checked? | Use `ast` on the candidate and a text scan on the original. | Decided in Step 1.4 |
| OD-3 | `gate_failed` has no value for a SEC-01 or SEC-03 violation. What does the judge return? | Add a `SECURITY_VIOLATION` value. | Decided in Step 1.4 |
| OD-4 | What does `analyzer.py` do when files import each other? | Stop with an error that names the files. | Decided in Step 1.3 |
| OD-5 | Python 3.14 accepts some Python 2 syntax, and cached bytecode can hide a fix. How do verdicts stay reliable? | Run the judge only on Python 3.12, and run every check in a fresh temporary folder with the bytecode cache off. | Decided in Step 1.4 |
| OD-6 | How does the judge know which tests belong to a file? | By name: tests for `legacy_math.py` go in a class called `TestLegacyMath`. A file with no such class is an error, not a failed migration. | Decided in Step 1.4 |
| OD-7 | Where does migrated code go? | In `migrated/<folder name>/`, so the originals are never overwritten. Rejected code goes in a `rejected/` subfolder. | Decided in Sprint 2 |
| OD-8 | What happens to a file when a file it imports was not approved? | It is skipped, because its tests would fail for a reason that is not its own. | Decided in Sprint 2 |
| OD-9 | An LLM can answer differently from one run or model to the next. How is the retry loop tested? | With a scripted stand-in that gives fixed answers, so TC-03 to TC-06 test the loop and not the model. | Decided in Sprint 3 |
| OD-10 | Which files are used for the Sprint 4 benchmark? | New ones. The files in `sample_legacy_repo/` were used to improve the agent, so scores on them would look too good. | Decided in Sprint 3 |
| OD-11 | What happens if the test file changes during a job? | The job goes to a human at once, with no retry, because later attempts would be judged by changed tests. `main.py` then stops the whole run. | Decided in Sprint 3 |
| OD-12 | How are the baseline and the governed loop compared fairly? | `main.py` runs both with the same code. `--single-shot` only lowers the limit to 1 attempt. | Decided in Sprint 3 |
| OD-13 | How is the benchmark kept honest? | All files and tests in `benchmark_repo/` are finished before the model sees any of them. After the first run, the files, tests, prompt and judge are not changed to improve the score. The score is the number of approved files out of all files, and a skipped file counts as not approved. | Decided in Sprint 4 |
| OD-14 | Is Gemini supported, as first planned? | No, and it will not be built. The project uses Ollama only, so the code being migrated stays on the user's computer. Any other `LLM_PROVIDER` stops with an error. | Decided for v1.1 |
| OD-15 | A slow or busy computer can make correct code miss the 5-second limit. How is that told apart from an endless loop? | After a timeout, the judge runs the tests once more in a fresh folder. Both runs count as one attempt. If the computer stays busy, the second run can time out too. No benchmark file timed out, so the scores are not affected (OD-13). | Decided for v1.1 |
