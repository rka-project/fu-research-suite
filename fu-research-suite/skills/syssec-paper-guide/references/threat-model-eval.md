# Threat Model and Evaluation Gates

This reference defines the checks for stages T1 and T2 of the syssec paper guide. The IDs here (TM-1 to TM-8, AA-1 to AA-6) are the values that review findings use in their `category` field. Use ARP-P1 through ARP-P10 and the KOUWE- prefix (e.g., KOUWE-E1) for findings. The underlying catalog items are defined in the shared resource files; this page says when to apply them and where each one lands in RKA.

Call recipes for `set_claim_scope`, `create_experiment`, `create_mission`, and `record_execution_audit` are in the [RKA 3.1 playbook](../../research-orchestrator/references/rka-3.1-playbook.md).

## How the gates run

1. **T1, before any experiment is designed.** Draft TM-1 to TM-8 with the PI. Write each accepted item into `set_claim_scope` for every claim the paper will make, so all claims share one adversary.
2. **T2 at design time.** Check the proposed comparisons, sampling, metrics and boundaries. For approved defensive benchmarks record these in `create_experiment`.
3. **T2 after results.** Audit the recorded evidence with `record_execution_audit`. Narrow unsupported claims or tell the PI what remains unknown.

A gate passes only with a pointer to evidence: a manuscript location, an RKA id, or both. "Not applicable" is acceptable with a stated reason.

## Threat model items (T1)

Every item needs at least one explicit sentence in the paper. Write the threat model as a definition, as described in [prose-craft-syssec.md](./prose-craft-syssec.md) §10.

| ID | Item | Passes when | `claim_scope` condition kind |
|---|---|---|---|
| TM-1 | System model and assets | The protected objects are named: data, control loop, firmware image, sensor readings, model weights, agent tool permissions | `environment`, `platform` |
| TM-2 | Security goals | Goals are testable properties (integrity of actuator commands, confidentiality of a key, availability of the brake controller, a safety invariant), not "secure" | `assumption` (goal statement), plus the claim's falsifier |
| TM-3 | Adversary capabilities | Network position; physical proximity and channel (RF, acoustic, laser, EM injection); code-execution level; knowledge of the defense (black, gray, white box); compute, power, or money budget | `threat_model` |
| TM-4 | Trust assumptions and TCB | The trusted parts are listed (hardware root of trust, TEE, OS, bootloader, cloud backend, vendor) with the TCB's size or composition | `assumption`, `platform` |
| TM-5 | Out-of-scope threats | Each excluded attack is listed with a concrete reason | `threat_model` (as an explicit exclusion) |
| TM-6 | Realism | Devices, CVEs, incidents, or standards show the capability is real, neither inflated nor understated | `threat_model`; cite with `record_literature` ids |
| TM-7 | Consistency with evaluation | The evaluated attacker matches TM-3: not weaker (a strawman), and not stronger without saying so | Checked against `experiment_runs`; see below |
| TM-8 | Safety and security interaction (CPS) | How attack consequences meet failsafes, interlocks, or human-in-the-loop control | `environment`, `assumption` |

**TM-7 is CRITICAL when it fails** and blocks T2: if the evaluated adversary is weaker than the stated one, every effectiveness number in the paper measures the wrong thing. Check it by comparing each run's configuration in `experiment_runs` against the TM-3 conditions.

Example conditions for an invented smart-hub prompt-injection defense:

```json
[
  {"kind":"environment","key":"protected_asset","operator":"equals","value":"household command authorization"},
  {"kind":"threat_model","key":"adversary_goal","operator":"equals","value":"unauthorized command"},
  {"kind":"threat_model","key":"untrusted_input","operator":"one_of","value":["web content","email content"]},
  {"kind":"assumption","key":"secure_boot","operator":"equals","value":"trusted"}
]
```

These are `ClaimScopeCondition` objects for TM-1 through TM-3 and a trust assumption. A reviewed `bounded` scope also requires `allowed_extensions`. For `falsifier_status: "not_applicable"` supply `falsifier_rationale`.

Set `falsifier` on each claim to the observation that would refute it under these conditions, and keep `review_status: draft` until the PI reviews the scope.

## Adaptive-adversary evidence (T2)

For a defense claim that covers an informed adversary, review the existing results against the assumptions in TM-3. Apply the checks that affect that specific claim. For attack studies, use these prompts to interpret already reported measurements, including limitations and the scope of the tested countermeasure.

| ID | Question about the existing evidence |
|---|---|
| AA-1 | What knowledge and access does the stated adversary have? |
| AA-2 | Does a recorded evaluation address adaptation to the proposed defense? If it covers only fixed inputs, bound the claim accordingly. |
| AA-3 | What resource limit, denominator and uncertainty accompany each reported outcome? |
| AA-4 | Are the comparisons internally consistent? An unexpected ordering calls for explanation. An unbounded success rate of 100% is not a universal requirement. |
| AA-5 | Which assumptions remain untested, and how do they limit the conclusion? |
| AA-6 | What latency, resource cost and rate of false alarms were measured under the stated workload? |

For defensive evaluation, link the original evidence, map its baseline and metric to the specific research claim, and record scope limitations. Flag missing evidence for PI review.

## ML-for-security pitfalls (Arp'22, P1 to P10)

Apply to every paper where a learned model detects, classifies, or attacks. Each pitfall needs "handled in §x" or "not applicable because ...". Full check questions and examples are in [arp22_ml_sec.yaml](../../../resources/pitfalls/arp22_ml_sec.yaml).

| Stage | Pitfalls | Design-time field | Audit dimension |
|---|---|---|---|
| Data collection and labeling | P1 sampling bias, P2 label inaccuracy | `failure_criteria` on dataset provenance; `dataset` scope condition | `data_leakage`, `scope_alignment` |
| System design and learning | P3 data snooping, P4 spurious correlations, P5 biased parameter selection | Temporal split and held-out tuning set written in the plan | `data_leakage`, `reproducibility` |
| Performance evaluation | P6 inappropriate baseline, P7 inappropriate measures, P8 base-rate fallacy | `baselines` include a simple rule or signature method; `metrics` include precision, recall, and alerts per day at the deployment base rate | `baseline_fairness`, `metric_correctness` |
| Deployment and operation | P9 lab-only evaluation, P10 inappropriate threat model | Real-device or drift run; links to the AA gate | `scope_alignment`, `other` |

## Benchmarking flaws (van der Kouwe'19, A1 to F4)

Apply to every system or defense paper that reports overhead or performance. The paraphrased checks and their catalog identifiers are in [kouwe19_bench.yaml](../../../resources/pitfalls/kouwe19_bench.yaml).

| Group | IDs | Design-time field | Audit dimension |
|---|---|---|---|
| Selective benchmarking | A1–A3 | `metrics` cover possible slowdowns; the full suite is planned or the subset is justified | `scope_alignment` |
| Improper handling of results | B1–B5 | `metrics` name the mean (geometric for ratios), variance, run count and arithmetic for overhead (KOUWE-B3) | `metric_correctness` |
| Wrong benchmarks | C1–C3 | Real platform, not a simulator; calibration and test data separated | `reproducibility`, `data_leakage` |
| Improper comparison | D1–D3 | `baselines` include the unmodified system and competitors at current versions with equal configuration | `baseline_fairness` |
| Benchmarking omissions | E1–E4 | Every contribution has a metric; memory and binary size alongside runtime; false positives and negatives; per-component increments | `metric_correctness`, `scope_alignment` |
| Missing information | F1–F4 | Platform and software versions captured in `create_experiment_run` config; give individual overheads when reporting their ratio (KOUWE-F4) | `reproducibility` |

## Auditing results

After each run, record one `record_execution_audit` with `target_type: experiment_run` (or `experiment_observation` for a single figure). Use one `checks[]` entry per dimension, status `pass`, `warn`, `fail`, or `not_checked`, and a note that cites the gate ID, for example `"note": "AA-6: verified the reported false-positive denominator against Table 3"`. Choose the verdict this way:

- `verified`: every applicable gate passed.
- `verified_with_caveats`: only MAJOR or MINOR gaps, each reflected in the claim's scope.
- `disputed`: the run's configuration contradicts the threat model (TM-7) or a baseline is unfair.
- `failed`: the artifact does not reproduce or the metric is wrong.

Prefer an auditor tool different from the executor that produced the run. A `disputed` or `failed` verdict sends the claim back to Loop A: review the recorded data with the PI and tighten `set_claim_scope` as needed. The prose does not change until the evidence does.

When the draft reaches review, findings use these IDs as `category` (for example `TM-7`, `AA-2`, `ARP-P8`, `KOUWE-B5`). The [grounded review skill](../../grounded-review-and-polish/SKILL.md) consumes them.
