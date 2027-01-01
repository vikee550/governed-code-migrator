# Governed Legacy Code Modernization Agent

A command-line tool that upgrades Python 2.7 files to Python 3.12 with a local LLM, and accepts a file only if it passes a syntax check, a security check and its unit tests.

The LLM writes the code but never judges it. Ordinary Python tools (`ast` and `pytest`) decide. If a file still fails after three attempts, the tool stops and hands it to a person with a full report.

## Results

Measured on 10 Python 2.7 files with 79 tests, using `qwen2.5-coder:7b` on a laptop with a 6 GB RTX 3050 GPU.

| Mode | Approved | Time |
|---|---|---|
| Single-shot: 1 attempt per file | 1 of 10 | 175 s |
| Governed: up to 3 attempts, with the error sent back to the LLM | **3 of 10** | 547 s |

| File | Single-shot | Governed |
|---|---|---|
| `web_links.py` | approved | approved, 1 attempt |
| `stock_history.py` | rejected | approved, 2 attempts |
| `stock_levels.py` | rejected | approved, 3 attempts |
| `reorder_report.py` | skipped | human review |
| `customer_codes.py` | rejected | human review |
| `packing_queue.py` | rejected | human review |
| `price_list.py` | rejected | human review |
| `settings_file.py` | rejected | human review |
| `shift_rota.py` | rejected | human review |
| `invoices.py` | skipped | skipped |

A file is skipped, and counted as not approved, when a file it imports was not approved.

### What the results show

- **The tests are essential.** In single-shot mode the LLM's code parsed as valid Python 3 for 6 of the 8 files it tried, but 5 of those 6 were broken. A syntax check alone would have accepted all 6.
- **Some mistakes are silent.** The first version of `price_list.py` passed 11 of 12 tests. It charged 12 pence instead of 13 for one price, because `round` works differently in Python 3.
- **Retries help, but not reliably.** With retries, 8 files failed their first attempt and 2 of them recovered. For 4 others, the second attempt failed more tests than the first. For `packing_queue.py`, the LLM simply returned the original file.
- **This model is not good enough to work unattended.** Most files still needed a person. The value of the pipeline is that it says so instead of delivering broken code.

### How far to trust these numbers

- The benchmark files and tests were finished before the LLM saw them. The files, tests and prompt were not changed afterwards. The judge changed once, in v1.1: it now runs the tests again after a timeout. No benchmark file timed out, so this does not affect the results.
- It is a small benchmark: 10 short files written for this project, one model and one run per mode. The difference between 1 and 3 approved files is only an indication.
- The files deliberately contain many Python 2 features, so they may be harder than typical code of the same length.
- Approved means that the tests passed. Behavior that no test covers can still be wrong.

## How it works

1. `src/analyzer.py` finds which files import each other and puts them in order.
2. `src/agent.py` asks the LLM for a Python 3.12 version of one file.
3. `src/judge.py` checks that version: does it parse, does it add dangerous calls, and do the tests pass within 5 seconds?
4. `src/graph.py` sends the error back to the LLM and tries again, up to 3 attempts in total. After that it saves a JSON report.
5. `main.py` runs this for a whole folder.

| Safety rule | What it means |
|---|---|
| Tests are read-only | The LLM never sees the test file. If the file changes during a run, the run stops. |
| No endless loops | Tests are stopped after 5 seconds, and run once more in case the computer was busy. |
| No new dangerous calls | Code that adds `os.system`, `subprocess` or `eval` is rejected. |
| Limited attempts | Three attempts at most, then a person decides. |

These rules are not a full security sandbox: the tests run the migrated code on your computer. Only use the tool on code you trust.

## Setup

You need Python 3.12 (the judge refuses other versions) and [Ollama](https://ollama.com). Run these in the project folder:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama pull qwen2.5-coder:7b
```

If Ollama is not running, start it in a second terminal with `ollama serve`.

## Usage

```bash
python main.py my_old_code                        # small demo: one easy file
python main.py sample_legacy_repo                 # up to 3 attempts per file
python main.py sample_legacy_repo --single-shot   # 1 attempt per file
```

| Output | Where |
|---|---|
| Approved code | `migrated/<folder>/` |
| Rejected code | `migrated/<folder>/rejected/` |
| Reports for human review | `reports/*.json` |

Your original files are never changed. The exit code is 0 if every file was approved, 1 if some were not, and 2 if the run could not finish.

**To migrate your own folder**, add a `test_legacy.py` with one test class per file. The tests for `price_list.py` go in a class called `TestPriceList`. See `benchmark_repo/test_legacy.py` for examples.

## Tests and benchmark

```bash
python -m pytest tests                       # tests of the pipeline, no LLM needed
python main.py benchmark_repo --single-shot  # repeat the benchmark
python main.py benchmark_repo
```

Name the `tests` folder as shown. Plain `pytest` also collects the tests of the Python 2 samples, which fail until those files are migrated.

## Limits

- It works with Ollama only. Your code stays on your computer.
- All files must be in one folder. Subfolders are not read.
- Files must be short: up to 6,000 characters.

Requirements and design decisions are in [docs/MASTER_SPEC.md](docs/MASTER_SPEC.md).
