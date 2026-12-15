# req2model — AI Software Testing Prototype

Minimal Python prototype that uses a local LLM (`qwen2.5:1.5b` via Ollama) to turn natural-language engineering requirements into validated structured component models (JSON), built to demonstrate an automated multi-layer test and CI concept.

## Project Structure

```text
src/req2model/
  models.py         # Pydantic data contract & engineering type library (AllowedType)
  pipeline.py       # Prompt builder (v1/v2), JSON parser, LLMClient seam & CLI
  llms.py           # Local Ollama HTTP client (standard library only)
  sysml.py          # SysML v2 renderer (to_sysml) & validator (validate_sysml)
tests/
  eval_dataset.json # 8 invented engineering requirements with golden outputs
  test_unit.py      # Dimension 1: deterministic unit tests using FakeLLM
  test_ai_eval.py   # Dimension 2: multi-trial AI evaluation & regression tests
  test_sysml.py     # Dimension 3: SysML v2 syntax, type library & completeness tests
.github/workflows/
  ci.yml            # Automated CI pipeline (static -> unit -> Ollama AI eval -> reports)
```

## How to Run

**Prerequisites:** Python 3.11+, [`uv`](https://docs.astral.sh/uv/), and [Ollama](https://ollama.com/) running locally.

```bash
# 1. Install Python dependencies (locked via uv.lock) and pull the local model
uv sync --extra dev
ollama pull qwen2.5:1.5b

# 2. Run the SUT CLI (JSON or SysML v2 output)
uv run python -m req2model.pipeline
uv run python -m req2model.pipeline --sysml
uv run python -m req2model.pipeline "The signal generator shall specify its carrier frequency and output power."

# 3. Run static checks, unit tests & SysML tests (fast, no Ollama required)
uv run ruff format --check src tests
uv run ruff check src tests
uv run mypy src tests
uv run pytest tests/test_unit.py tests/test_sysml.py -v

# 4. Run AI evaluation & regression tests (requires running Ollama)
uv run pytest tests/test_ai_eval.py -v
```

Running `test_ai_eval.py` also generates a human-readable summary table at `reports/ai_eval_summary.md`.

## Design Decisions

- Engineering type library: Attribute types are constrained to a small engineering vocabulary (`Voltage`, `Mass`, `Capacity`, `Frequency`, `Power`, `Temperature`, `Real`, `Integer`, `Boolean`, `String`).
- Strict separation of deterministic vs. non-deterministic code: Prompt construction and JSON extraction/validation are deterministic functions isolated from the model behind `LLMClient`. Unit tests inject a 5-line `FakeLLM`, while AI tests use `OllamaLLM`.
- Local Ollama model (`qwen2.5:1.5b`): Runs locally and is small enough (~1 GB) to run directly inside GitHub Actions on CPU.
- Attribute name normalization: Scoring normalizes casing and spaces (`"Nominal Voltage"` and `"nominalVoltage"` both map to `"nominal_voltage"`) so harmless formatting variations do not create false failures.
- Risk-based metric prioritization: Attribute Recall is prioritized as a hard merge blocker over Attribute Precision.

## Known Limitations

- Substring JSON extraction (`find("{")` / `rfind("}")`): Cleanly strips markdown code in 6 lines, but would fail if trailing LLM commentary also contained curly braces.
- Formatting normalization vs. semantic synonyms: Normalization matches `nominalVoltage` to `nominal_voltage`, but counts semantic synonyms (e.g., `voltage` vs. `nominal_voltage`) as mismatches. 
- Small dataset and compact model: 8 test cases (`3` runs each = `24` trials) on a `1.5B` model (`type_accuracy = 0.812`) keeps CI practical (~2–3 min on CPU), though slower than a mock.
- Simplified SysML v2 validator: Regex-based check covers flat `part def` blocks with `attribute name : Type;` lines, not nested sub-parts, ports, or comments.

---

## One-Page Test Concept: How the Three Dimensions Work Together

```text
[Code / Prompt Change]
         │
         ▼
1. Static & Unit Tests ──► Fail? Block merge immediately
         │ Pass
         ▼
2. AI Quality & Regression Evals (3 x 8 real LLM runs) ──► Drop / below floor? Block merge
         │ Pass                                         └──► Precision drift? Report in summary
         ▼
3. SysML v2 Model Checks (syntax, type library, completeness) ──► Protect downstream MBSE tools
```

### 1. Static Code & Deterministic Unit Testing (`ruff`, `mypy`, `tests/test_unit.py`)
- What it verifies: Code formatting and linting (`ruff`), static type safety (`mypy`), and deterministic unit behavior (`build_prompt` input validation, `v1`/`v2` template selection, `parse_output` handling of markdown fences, broken JSON, and invalid Pydantic schemas, plus full pipeline wiring via `FakeLLM`).
- Role in CI: Hard merge blocker. Runs first in seconds so syntax, typing, or parser bugs fail immediately before spending CI time starting Ollama.

### 2. AI Output Quality & Regression Testing (`tests/eval_dataset.json`, `tests/test_ai_eval.py`)
- Handling non-determinism: Evaluates 8 invented engineering requirements across 3 seeded trials each and asserts aggregated mean metrics. Failed JSON/schema runs score 0 because zero usable attributes reach downstream tools.
- Regression detection: Compares current scores against an empirical `BASELINE` measured on prompt `v1`. Regression testing verifies that switching to a different prompt (e.g `v2`, which drops recall to `0.292`) is reliably caught when recall drops by more than 0.1.
- Blocking vs. Reporting policy in CI:
  - Block merge: `Schema Validity >= 0.90` (unparseable output crashes downstream tools), `Attribute Recall >= 0.85` and `recall_drop <= 0.10` (prevents silently losing stated requirements), and `Type Accuracy >= 0.70` (prevents invalid engineering types).
  - Report only: Attribute Precision is recorded in the report without blocking merges, avoiding noisy CI failures on minor extra attributes while keeping trends visible.

### 3. SysML v2 Model Testing (`src/req2model/sysml.py`, `tests/test_sysml.py`)
- What it verifies: `to_sysml()` renders validated `Component` objects into SysML v2 `part def` blocks, and `validate_sysml()` checks: (1) valid `part def` / `attribute` syntax, (2) all used types exist in `AllowedType`, and (3) all required attributes are present.
- Role in CI: Hard merge blocker (`tests/test_sysml.py` + end-to-end SysML validation on every LLM run in `tests/test_ai_eval.py`), ensuring generated models are safe for downstream MBSE tools.

### CI Visibility (`.github/workflows/ci.yml`)
- Every push, pull request, or manual `workflow_dispatch` runs the full pipeline on GitHub Actions, publishes `reports/ai_eval_summary.md` directly to the GitHub Job Summary (`$GITHUB_STEP_SUMMARY`), and uploads reports as downloadable artifacts 
- using `if: always()` so diagnostics remain visible even on blocked merges.
![image](image.png) evidence of pipeline run
