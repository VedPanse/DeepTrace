"""Offline search over evidence-selection harnesses for a change monitor."""

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class Harness:
    depth: int
    history: str

    def __post_init__(self):
        if type(self.depth) is not int or not 0 <= self.depth <= 2:
            raise ValueError("depth must be an integer from 0 to 2")
        if self.history not in ("none", "latest", "all"):
            raise ValueError("history must be none, latest, or all")


@dataclass(frozen=True)
class Case:
    name: str
    edges: tuple[tuple[str, str], ...]
    current: frozenset[str]
    history: tuple[frozenset[str], ...]
    review: bool


SEED = Harness(1, "none")
DEMO_CANDIDATES = tuple(
    Harness(depth, history)
    for depth in range(3)
    for history in ("none", "latest", "all")
)


def make_case(name, path, *, current=(), history=(), review):
    return Case(
        name, tuple(zip(path, path[1:])), frozenset(current),
        tuple(map(frozenset, history)), review,
    )


DEVELOPMENT = (
    make_case("release-check", ("release", "approval", "signoff"),
              current=("signoff",), review=True),
    make_case("billing-check-restored", ("billing", "review"),
              history=(("review",), ()), review=True),
    make_case("notes-only", ("docs", "owner"), current=("notes",), review=False),
    make_case("quota-still-pending", ("quota", "review"),
              current=("quota",), review=True),
)
HOLDOUT = (
    make_case("export-check", ("export", "validation", "schema"),
              current=("schema",), review=True),
    make_case("retention-check-restored", ("retention", "audit", "owner"),
              history=(("owner",), ()), review=True),
    make_case("unrelated-history", ("archive", "owner"),
              history=(("changelog",), ()), review=False),
    make_case("invoice-unchanged", ("invoice", "approval"), review=False),
)


def evidence(case, harness):
    scope = {case.edges[0][0]}
    for _ in range(harness.depth):
        scope.update({dependency for node, dependency in case.edges if node in scope})
    snapshots = {
        "none": (),
        "latest": case.history[-1:],
        "all": case.history,
    }[harness.history]
    return [case.current & scope, *(snapshot & scope for snapshot in snapshots)]


def evaluate(cases, harness):
    records = []
    for case in cases:
        selected = evidence(case, harness)
        records.append({
            "case": case.name,
            "expected_review": case.review,
            "predicted_review": any(selected),
            "evidence_items": sum(map(len, selected)),
        })
    return {
        "correct": sum(r["expected_review"] == r["predicted_review"] for r in records),
        "total": len(records),
        "evidence_items": sum(r["evidence_items"] for r in records),
        "cases": records,
    }


def search(candidates):
    leaderboard = [
        {"harness": asdict(harness), "development": evaluate(DEVELOPMENT, harness)}
        for harness in dict.fromkeys((SEED, *candidates))
    ]
    leaderboard.sort(key=lambda row: (
        -row["development"]["correct"], row["development"]["evidence_items"],
        row["harness"]["depth"],
    ))
    winner = Harness(**leaderboard[0]["harness"])
    return {
        "development_leaderboard": leaderboard,
        "held_out": {
            "seed": {"harness": asdict(SEED), **evaluate(HOLDOUT, SEED)},
            "selected": {"harness": asdict(winner), **evaluate(HOLDOUT, winner)},
        },
    }


def proposal_prompt():
    cases = [
        {
            "name": case.name, "edges": case.edges, "current": sorted(case.current),
            "history": [sorted(snapshot) for snapshot in case.history],
            "expected_review": case.review,
        }
        for case in DEVELOPMENT
    ]
    return (
        "Propose up to nine evidence-selection harnesses for a change-review monitor. "
        "Seed from " + json.dumps(asdict(SEED)) + ". "
        "Return only a JSON array of objects with depth (integer 0–2) and history "
        "(none, latest, or all). Depth follows dependency edges from the first "
        "edge's source. Current evidence is always included for in-scope nodes. "
        "History runs oldest to newest. The fixed monitor flags review if any "
        "selected snapshot contains an in-scope change. Optimize development "
        "accuracy, then minimize selected evidence items.\n\nDevelopment cases:\n"
        + json.dumps(cases, indent=2)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--proposal-prompt", action="store_true")
    mode.add_argument("--candidates", type=Path, help="JSON array proposed by a model")
    args = parser.parse_args()
    if args.proposal_prompt:
        print(proposal_prompt())
        return

    candidates = DEMO_CANDIDATES
    if args.candidates:
        try:
            rows = json.loads(args.candidates.read_text(encoding="utf-8"))
            if not isinstance(rows, list) or not 1 <= len(rows) <= 9:
                raise ValueError("provide a JSON array of one to nine candidates")
            candidates = tuple(Harness(**row) for row in rows)
        except (OSError, TypeError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(search(candidates), indent=2))


if __name__ == "__main__":
    main()
