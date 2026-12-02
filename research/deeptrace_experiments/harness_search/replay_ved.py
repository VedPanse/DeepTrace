"""Compare decision rules using saved application-monitor verdicts."""

import json
from pathlib import Path


ANALYSIS = (
    Path(__file__).resolve().parent.parent / "application_monitor/results/analysis.json"
)
DEVELOPMENT_FAMILIES = {0, 2, 4}

# Inference is frozen. These candidates combine verdicts from existing prompts.
RULES = {
    "Dependencies only": lambda votes: votes["graph"],
    "Either structured view": lambda votes: (
        votes["graph"] or votes["graph_assumption_history"]
    ),
    "Both structured views": lambda votes: (
        votes["graph"] and votes["graph_assumption_history"]
    ),
    "Three-view majority": lambda votes: sum(
        votes[arm] for arm in ("current", "graph", "graph_assumption_history")
    ) >= 2,
}


def score(cases, rule):
    predictions = [(case["expected"], rule(case["votes"])) for case in cases]
    return {
        "correct": sum(expected == predicted for expected, predicted in predictions),
        "total": len(predictions),
        "violations_caught": sum(expected and predicted for expected, predicted in predictions),
        "false_alarms": sum(not expected and predicted for expected, predicted in predictions),
    }


def main():
    rows = json.loads(ANALYSIS.read_text(encoding="utf-8"))["rows"]
    cases = {}
    for row in rows:
        case = cases.setdefault(row["case_id"], {
            "family": row["family"], "expected": row["expected"], "votes": {},
        })
        case["votes"][row["arm"]] = row["predicted"]

    development = [case for case in cases.values() if case["family"] in DEVELOPMENT_FAMILIES]
    held_out = [case for case in cases.values() if case["family"] not in DEVELOPMENT_FAMILIES]
    development_scores = {name: score(development, rule) for name, rule in RULES.items()}
    selected = max(development_scores, key=lambda name: (
        development_scores[name]["correct"],
        -development_scores[name]["false_alarms"],
    ))
    print(json.dumps({
        "selected_on_development": selected,
        "development": development_scores,
        "held_out": {name: score(held_out, rule) for name, rule in RULES.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
