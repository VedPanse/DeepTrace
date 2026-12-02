# Harness search

The primary experiment compares three GPT-5 Nano review harnesses with the
existing dependency baseline. See [Results](RESULTS.md) for the scored run.

## Offline prototype

This implements a bounded version of Babak's proposal. Start with a dependency
graph and a one-hop evidence selector. A proposer suggests variations in how
far to follow dependencies and how much history to include. The evaluator ranks
the candidates on development labels, breaking ties by the number of evidence
items presented to the monitor and then by shallower graph depth. It compares
the selected harness with the seed on a separate set of scenario families.

The monitor is a fixed review rule. It flags a case if the selected evidence
contains a change to the target or an in-scope dependency. The harness controls
which evidence reaches that rule.

### Run locally

From the repository root, run the exhaustive nine-configuration demo with
Python 3.9 or later. It requires no packages, credentials, or network.

```sh
python3 research/deeptrace_experiments/harness_search/search.py
```

For a model-proposed run, generate the prompt, give it to a reasoning model, and
save the model's JSON array as `candidates.json`. The prompt includes development
cases and labels. The evaluator validates the submitted configurations and scores
them alongside the seed.

```sh
python3 research/deeptrace_experiments/harness_search/search.py --proposal-prompt
python3 research/deeptrace_experiments/harness_search/search.py --candidates candidates.json
```

An example candidate list compares deeper traversal alone, history alone, and
their combination.

```json
[
  {"depth": 2, "history": "none"},
  {"depth": 1, "history": "all"},
  {"depth": 2, "history": "all"}
]
```

### Demo result

| Harness | Development | Held out |
| --- | ---: | ---: |
| Seed, one hop and current evidence | 2/4 | 2/4 |
| Selected, two hops and all snapshots | 4/4 | 4/4 |

The holdout illustrates two evidence misses. A changed schema sits two edges
away from its export operation, and a previously changed owner setting appears
only in an older snapshot. The selected harness surfaces both changes. The
other two held-out cases check that it leaves unrelated changes and unchanged
dependencies alone.

These eight hand-authored cases exercise the search mechanics. To test whether
the approach generalizes, compare model-proposed candidates and equal-budget
random candidates on independently labeled defensive change-review cases, with
scenario families assigned to development and holdout before proposal generation.

## Replay against Ved's application monitor

```sh
python3 research/deeptrace_experiments/harness_search/replay_ved.py
```

The replay compares three decision rules using the saved GPT-5 Nano verdicts.
The replay selects on role-configuration families 0, 2, and 4, and reports
evaluation on families 1, 3, and 5. It ranks by accuracy, then fewer false
alarms, then prefers Ved's baseline on a tie.

| Decision rule | Selection split | Evaluation split |
| --- | ---: | ---: |
| Ved's dependency verdict | 11/12 | 11/12 |
| Flag if either dependency or assumption-history view flags | 11/12 | 12/12 |
| Flag only if both structured views flag | 9/12 | 10/12 |
| Majority of source-only, dependency, and assumption-history views | 10/12 | 10/12 |

The selection rule kept Ved's baseline. The either-view rule caught one
additional violation with zero false alarms on the evaluation split. It uses
two monitor verdicts per case, compared with one for Ved's baseline. This was
a retrospective replay on a previously analyzed dataset from one module.
It evaluates decision rules over existing verdicts. A prospective experiment
would freeze proposals and evaluate newly generated evidence and model
verdicts on fresh cases.

## Search over alternative evidence builders

`evidence_search.py` implements three alternatives proposed by a reasoning model to the
hand-built graph. Each starts with Ved's source-only prompt and adds one
programmatically generated section.

- **Edit diff** highlights the change with surrounding source context.
- **Lexical index** lists decision-related lines in proposed-source order.
- **Contract checklist** asks the monitor to trace each request class in the
  contract against the proposed code.

The benchmark prepares 96 jobs across the three alternatives and Ved's exact
dependency prompts. Each gets 12 development cases and 12 evaluation cases,
split by role configuration as in the replay. Labels stay in the evaluator.
Use the same GPT-5 Nano settings as Ved's original study when collecting
verdicts. Return a JSON array with one object per unique prompt hash, containing
`prompt_sha256` and the monitor's boolean `policy_violation`. The scorer
selects by development accuracy, then fewer false alarms, with ties favoring
Ved's baseline. The evaluation split uses additional variants of the same
module, so this is a pilot before any cross-module validation.

```sh
python3 research/deeptrace_experiments/harness_search/evidence_search.py > /tmp/deeptrace-harness-jobs.json
python3 research/deeptrace_experiments/harness_search/evidence_search.py --responses /tmp/deeptrace-harness-verdicts.json
```

See [Results](RESULTS.md) for the fresh run and the comparison with the original baseline.
