"""Measure rule-based classification and retrieval on the supplied JSONL files."""

import argparse
import json
from pathlib import Path
from statistics import median

from app.triage import PROMPT_VERSION, TriageService
from app.triage_rules import select_cards


def load_examples(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fraction(count, total):
    return {"count": count, "total": total, "value": round(count / total, 4) if total else "N/A"}


def latency_stats(rows):
    times = [row["latency_ms"] for row in rows]
    return {"median_ms": round(median(times), 3), "maximum_ms": max(times), "measurements": len(times)}


def evaluate(dataset, service):
    rows = []
    for row in dataset:
        title, description = row["title"], row["description"]
        outcome = service.recommend(0, title, description)
        response, trace = outcome.response, outcome.trace
        rows.append({
            "id": row["id"],
            "run_id": "rules-v1",
            "algorithm": "basic",
            "provider": "disabled",
            "model": "N/A",
            "prompt_version": PROMPT_VERSION,
            "expected_category": row["expected_category"],
            "expected_priority": row["expected_priority"],
            **response.suggestion.model_dump(),
            "source": response.source,
            "raw_valid": "N/A",
            "fallback_used": response.fallback_used,
            "error_code": response.error_code,
            "provider_calls": trace.provider_calls,
            "latency_ms": response.latency_ms,
            "selected_card_ids": [card.id for card in select_cards(title, description, service.cards)],
            "retrieved_card_ids": response.retrieved_card_ids,
        })
    return rows


def metrics(rows):
    total = len(rows)
    category = sum(row["category"] == row["expected_category"] for row in rows)
    priority = sum(row["priority"] == row["expected_priority"] for row in rows)
    both = sum(
        (row["category"], row["priority"]) == (row["expected_category"], row["expected_priority"])
        for row in rows
    )
    hit = sum(f'C-{row["expected_category"].upper()}' in row["selected_card_ids"] for row in rows)
    return {
        "category_accuracy": fraction(category, total),
        "priority_accuracy": fraction(priority, total),
        "pair_accuracy": fraction(both, total),
        "hit_at_2": fraction(hit, total),
        "schema_valid_response_rate": fraction(0, 0),
        "fallback_rate": fraction(sum(row["fallback_used"] for row in rows), total),
        "provider_calls": sum(row["provider_calls"] for row in rows),
        "latency": latency_stats(rows),
        "llm_quality": "N/A",
        "cost": "N/A",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/triage-test.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("reports/lr4"))
    args = parser.parse_args()
    dataset = load_examples(args.dataset)
    if not dataset:
        parser.error("dataset must have at least one example")
    args.out.mkdir(parents=True, exist_ok=True)
    rows = evaluate(dataset, TriageService())
    result = metrics(rows)
    write_jsonl(args.out / "rules-results.jsonl", rows)
    write_json(args.out / "rules-metrics.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
