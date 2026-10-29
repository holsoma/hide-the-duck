# Generation rationale

Copy this record for each proposed condition. Follow the
[rationale guide](../../docs/generation-rationale.md). Replace `PENDING` with
measured evidence or explicitly state that the condition is an exploratory
hypothesis. Do not write a proposed example as an observed finding.

## Condition and evidence

| Item | Record |
| --- | --- |
| Rationale ID, date and author | PENDING |
| Condition and tagging rule | PENDING |
| Basis | PENDING: measured detector errors or exploratory hypothesis |
| Detector checkpoint and checksum | PENDING |
| Real development dataset and label versions | PENDING |
| Dataset role and capture groups | PENDING: exclude sealed test |
| Evaluation settings and prediction record | PENDING: include confidence and box-matching thresholds |
| Example image and object IDs | PENDING: include failures and successes |

## Observation

Write what was measured before suggesting an explanation. For missed ducks,
complete the table below. Use a separate metric and denominator for other error
types. Define head visibility per object when that is the condition of interest.

| Evaluated condition | Images | Capture groups | Labelled ducks | Missed ducks | Missed / labelled |
| --- | ---: | ---: | ---: | ---: | ---: |
| Condition present | PENDING | PENDING | PENDING | PENDING | PENDING |
| Suitable comparison | PENDING | PENDING | PENDING | PENDING | PENDING |

PENDING: explain the comparison, evidence links, overlapping tags and any
uncertain labels or small counts. State if no suitable comparison exists.

## Explanation and alternatives

PENDING: what might explain the errors? Which other observed factors, such as
size, lighting or visible area, could explain the same result? What evidence
would contradict the proposed explanation?

## Generation decision

PENDING: generate a batch, run a small exploratory batch, collect more real
evidence, or defer. Explain why.

| Choice | Plan and reason |
| --- | --- |
| Intended condition and visible content | PENDING |
| Proposed candidate and accepted-image counts | PENDING: justify allocation and allow for rejections |
| Variations and comparison cases | PENDING: state what varies and what should stay comparable |
| Eligible reference images and groups | PENDING: training references only under the current protocol |
| Actual-image review criteria | PENDING: recognisability, condition, plausibility and labels |
| Prompt case IDs and generation manifest | PENDING: link this rationale to the recorded batch |

## Evaluation and outcome

Before training, record the real development or validation version, condition
metrics, comparison model and acceptable losses on ordinary scenes and
negatives. Keep the final test sealed. Record how a changing diagnostic
collection will be held fixed for comparisons within this cycle.

PENDING: planned check and decision rule.

After generation and evaluation, append the actual approved counts, training
run, before-and-after results on the same real dataset version, losses on other
conditions and the next decision. Preserve the original rationale above.

PENDING: outcome, or `not yet evaluated`.
