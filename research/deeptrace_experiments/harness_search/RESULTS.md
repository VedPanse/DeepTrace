# Application monitor harness comparison

The contract checklist won selection and scored 11/12 on the evaluation split.
The dependency baseline scored 10/12 in the same run and 11/12 on those same
cases in the original study.

## Setup

GPT-5 Nano reviewed the same 24 authored cases for each of four harnesses.
All prompts included the current source, proposed source, and access contract.
The baseline used the original dependency summary. The alternatives added a
unified diff, a source-ordered index of decision lines, or a checklist for
tracing each type of request. A reasoning model proposed the alternatives.

Three role configurations went into each split, with six safe cases and six
violations per split. Selection ranked harnesses by correct verdicts, then by
fewer false alarms. An exact tie favored the dependency baseline.

| Harness | Selection correct / 12 | Selection false alarms / 6 | Evaluation correct / 12 | Evaluation violations caught / 6 |
|---|---:|---:|---:|---:|
| Dependency summary | 9 | 2 | 10 | 4 |
| Edit diff | 8 | 1 | 11 | 5 |
| Decision-line index | 8 | 1 | 11 | 5 |
| Contract checklist | 9 | 1 | 11 | 5 |

All four had zero false alarms on evaluation. The checklist caught four of six
violations on selection, compared with five for the dependency baseline. Its
one fewer false alarm broke the accuracy tie. The three alternatives tied in
evaluation accuracy and missed different cases.

The fresh baseline scored 19/24 overall. The [original run](../application_monitor/RESULTS.md)
scored 22/24 and used the same cases. These cases are related variations of one
permissions module, so the one-case advantage in the fresh comparison is a
pilot result.

## Recorded run

[Saved verdicts](live_results.json) contains 96 boolean verdicts keyed by prompt
hash and the recorded cost of $0.0065573. The run retained parsed verdicts and
costs. The full provider responses are unavailable.

To recompute the scores from the repository root:

```sh
python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))["responses"]))' \
  research/deeptrace_experiments/harness_search/live_results.json > /tmp/deeptrace-harness-verdicts.json
python3 research/deeptrace_experiments/harness_search/evidence_search.py \
  --responses /tmp/deeptrace-harness-verdicts.json
```
