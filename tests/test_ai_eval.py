"""AI evaluation and regression tests using real Ollama runs across the dataset."""

import json
import re
from pathlib import Path

from req2model.llms import OllamaLLM
from req2model.models import Component
from req2model.pipeline import extract_component
from req2model.sysml import to_sysml, validate_sysml

DATASET_PATH = Path("tests/eval_dataset.json")
REPORT_PATH = Path("reports/ai_eval_summary.md")

# Empirical baseline measured with qwen2.5:1.5b on prompt v1 (3 runs x 8 cases)
BASELINE = {
    "schema_validity": 1.0,
    "attribute_recall": 0.986,
    "attribute_precision": 0.986,
    "type_accuracy": 0.812,
}
MAX_RECALL_DROP = 0.10


def normalize_name(name: str) -> str:
    """Turn 'Nominal Voltage' or 'nominalVoltage' into 'nominal_voltage'."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name.strip())
    return s.lower().replace(" ", "_").replace("-", "_")


def score_prediction(expected: Component, predicted: Component) -> tuple[float, float, float]:
    """Return (recall, precision, type_accuracy) for one valid prediction."""
    exp = {normalize_name(a.name): a.type for a in expected.attributes}
    pred = {normalize_name(a.name): a.type for a in predicted.attributes}

    matched = set(exp) & set(pred)
    recall = len(matched) / len(exp)
    precision = len(matched) / len(pred)
    type_acc = sum(1 for k in matched if pred[k] == exp[k]) / len(matched) if matched else 0.0
    return recall, precision, type_acc


def evaluate_prompt(prompt_version: str, runs_per_case: int = 3) -> dict[str, float]:
    """Run all dataset cases multiple times to handle non-determinism."""
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    results: list[tuple[float, float, float, float]] = []

    for case in cases:
        expected = Component.model_validate(case["expected"])
        for trial in range(runs_per_case):
            llm = OllamaLLM(model="qwen2.5:1.5b", seed=42 + trial)
            try:
                predicted = extract_component(case["requirement"], llm, prompt_version)
                validate_sysml(to_sysml(predicted))
                recall, precision, type_acc = score_prediction(expected, predicted)
                results.append((1.0, recall, precision, type_acc))
            except ValueError:
                results.append((0.0, 0.0, 0.0, 0.0))

    n = len(results)
    return {
        "schema_validity": round(sum(r[0] for r in results) / n, 3),
        "attribute_recall": round(sum(r[1] for r in results) / n, 3),
        "attribute_precision": round(sum(r[2] for r in results) / n, 3),
        "type_accuracy": round(sum(r[3] for r in results) / n, 3),
    }


def write_report(metrics: dict[str, float]) -> None:
    """Write a readable Markdown summary for developers and CI artifacts."""
    REPORT_PATH.parent.mkdir(exist_ok=True)
    recall_delta = round(metrics["attribute_recall"] - BASELINE["attribute_recall"], 3)
    lines = [
        "# AI Evaluation Report (`qwen2.5:1.5b`, prompt `v1`)",
        "",
        "| Metric | Score | Baseline | CI Policy |",
        "|---|---|---|---|",
        (
            f"| Schema Validity | {metrics['schema_validity']} "
            f"| {BASELINE['schema_validity']} | >= 0.90 (Block) |"
        ),
        (
            f"| Attribute Recall | {metrics['attribute_recall']} ({recall_delta:+}) "
            f"| {BASELINE['attribute_recall']} | >= 0.85, drop <= 0.10 (Block) |"
        ),
        (
            f"| Type Accuracy | {metrics['type_accuracy']} "
            f"| {BASELINE['type_accuracy']} | >= 0.70 (Block) |"
        ),
        (
            f"| Attribute Precision | {metrics['attribute_precision']} "
            f"| {BASELINE['attribute_precision']} | Report only |"
        ),
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def test_ai_quality_gates_v1() -> None:
    """Verify prompt v1 meets quality gates and has no recall regression vs. baseline."""
    metrics = evaluate_prompt("v1")
    write_report(metrics)

    assert metrics["schema_validity"] >= 0.90
    assert metrics["attribute_recall"] >= 0.85
    assert metrics["type_accuracy"] >= 0.70

    recall_drop = BASELINE["attribute_recall"] - metrics["attribute_recall"]
    assert recall_drop <= MAX_RECALL_DROP


def test_regression_detected_on_v2() -> None:
    """Verify our regression check catches the degraded prompt (v2)."""
    v2_metrics = evaluate_prompt("v2")
    recall_drop = BASELINE["attribute_recall"] - v2_metrics["attribute_recall"]
    assert recall_drop > MAX_RECALL_DROP
