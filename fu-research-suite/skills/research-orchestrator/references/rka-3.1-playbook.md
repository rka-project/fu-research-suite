# RKA Core 3.1.0 Playbook

Exact call shapes for the RKA operations this suite relies on. Field names and enum values were taken from the typed argument models and operation notes shipped in `rka-core` 3.1.0. When in doubt, ask the server: `rka_describe("<operation>")` returns the live schema and wins over this file.

All IDs below (`prj_01EXAMPLE`, `dec_01EXAMPLE`, ...) are placeholders. The running example compares timestamp completeness in archived benign telemetry from two sensor models. No number in this file is a real result.

Related references: [executor-dispatch.md](./executor-dispatch.md) for the commands that produce the runs and reports recorded here, and [authoring-ir-guide.md](./authoring-ir-guide.md) for how claims become admitted manuscript targets.

## 1. The five MCP tools

| Tool | Use |
|---|---|
| `rka_query(args={...})` | Every read. `args.operation` selects the operation |
| `rka_execute(args={...})` | Every write and lifecycle change |
| `rka_describe(operation="...")` | Schema, enums, examples, related operations. `""` lists the default operation index; `include_preview=true` also lists preview operations |
| `rka_list_skills()` | Lists packaged role guides |
| `rka_read_skill(name=..., reference=...)` | Reads a guide: `brain`, `executor`, `pi`, or `mcp-credentials`; `reference` names a file inside it such as `workflows.md` |

```json
{"tool": "rka_describe", "operation": "set_claim_scope"}
{"tool": "rka_read_skill", "name": "brain", "reference": "workflows.md"}
```

Rules that apply to every call:

- Every project-scoped operation needs `project_id` on every call. There is no active project. `list_projects`, `portfolio_overview`, `capabilities`, `health`, and `create_project` are the unscoped exceptions.
- The typed layer rejects out-of-set enum values before the call leaves the client. If a call fails validation, read the enum, do not guess a synonym.
- Decisions require a non-empty `related_journal`. Missions require `motivated_by_decision`. PI-sourced notes require `source: "pi"` and `verbatim_input` with the PI's exact words.

## 2. Session start

```json
{"operation": "portfolio_overview", "active_only": true, "active_days": 30}
{"operation": "context", "project_id": "prj_01EXAMPLE"}
{"operation": "status", "project_id": "prj_01EXAMPLE"}
{"operation": "checkpoints", "project_id": "prj_01EXAMPLE", "filters": {"status": "open"}}
```

All four go through `rka_query`. `portfolio_overview` returns counts only, never record contents: open checkpoints, pending, active and blocked missions, pending review items and interpretation candidates, stale claims, and reported missions without a passing execution audit. Use it to choose a project, then read that project's details.

## 3. Checking claims: `claim_verification_pack`

```json
{
  "operation": "claim_verification_pack",
  "project_id": "prj_01EXAMPLE",
  "claim_ids": ["clm_01COVERAGE", "clm_01COMPLETENESS"],
  "limit": 25
}
```

Selectors: `claim_ids`, `cluster_ids` (members included), `research_question_ids`, `angle_queries` (short 1 to 4 word queries). Give at least one. `limit` is 1 to 100, default 25. The call is read-only and does not judge the claim.

Response top level: `claims` (one pack per claim), `claim_count`, `matched_count`, `truncated` (more matched than `limit`), `not_found` (selector ids absent from the project), and `warning_counts` keyed by code.

Each pack holds `claim` (text, `evidence_status`, `verified`, staleness and currentness fields), `scope` (`readiness`, `findings`, `contract`), `evidence` (reviewed evidence relations with observation direction, value, sample size, locators, run and audit state), `evidence_summary`, `contradictions`, `review_flags`, `clusters`, and `warnings`. Each warning is `{"code": ..., "message": ..., <related ids>}`.

Match each requested `claim.id` in `claims[]`. Inspect `not_found` and `truncated`; resolve missing selectors or re-query smaller batches before admission. Read `claim.evidence_status`, `scope.readiness`, `scope.contract.review_status` and `scope.contract.revision`. Verify the selected observation, role, locator and supported portion of any partially supported proposition.

### Warning codes

These codes were confirmed in the 3.1.0 source of the pack service.

| Code | Meaning | Default gate treatment |
|---|---|---|
| `claim_not_reviewed` | `evidence_status` is `unassessed` | Block |
| `claim_evidence_contradicted` | Recorded assessment is `contradicted` | Block; back to science |
| `claim_evidence_inconclusive` | Recorded assessment is `inconclusive` | Block, or rewrite the claim as open |
| `claim_not_current` | Claim is stale, retracted, superseded, or expired | Block; run impact review |
| `claim_currency_uncertain` | Currency has warnings but is not definitively stale | Ask the PI |
| `scope_not_ready` | Scope readiness is `missing`, `stale`, `incomplete`, or `needs_review` | Block; fix with `set_claim_scope` |
| `open_contradiction` | A current rival claim is linked | Block until resolved or scoped apart |
| `counterevidence_present` | Reviewed observations count against the claim | Disclose or narrow; PI decides |
| `no_reviewed_evidence` | No active reviewed evidence relation links an observation | Block |
| `observation_without_locator` | An observation has no evidence locator | Block for quantitative claims; add a locator |
| `run_not_succeeded` | The producing run's status is not `succeeded` | Block |
| `run_not_audited`, `mission_not_audited` | No execution audit recorded | Block; dispatch a Checker |
| `run_audit_disputed`, `run_audit_failed`, `mission_audit_disputed`, `mission_audit_failed`, `observation_audit_disputed`, `observation_audit_failed` | Latest audit verdict is not passing | Block |
| `run_audit_not_independent`, `mission_audit_not_independent`, `observation_audit_not_independent` | Passing audit was made with the same tool that did the work | Block until an independent audit exists, unless the PI accepts it |

Only linked runs and missions produce `*_not_audited`. Core does not emit `observation_not_audited`. Passing audits with `independent: null` generate no `*_audit_not_independent` warning. Require `independent === true` on each relevant audit when independent verification is required; record the basis for any PI waiver of a blocking warning.

## 4. Decisions and notes

Keep raw manuscript drafts and author style profiles outside Core notes.

```json
{
  "operation": "record_note",
  "project_id": "prj_01EXAMPLE",
  "type": "note",
  "source": "pi",
  "verbatim_input": "Limit the completeness claim to these two archived sensor exports.",
  "content": "PI scope directive for timestamp completeness: restrict to the two recorded exports.",
  "provenance": {
    "related_decisions": [
      "dec_01EXAMPLE"
    ]
  },
  "tags": [
    "scope",
    "paper-sp27"
  ]
}
```

```json
{
  "operation": "record_decision",
  "project_id": "prj_01EXAMPLE",
  "question": "How will the paper measure missing timestamps?",
  "chosen": "Count missing timestamps per archived record, separately by sensor model.",
  "rationale": "Each export includes a manifest with the number of records.",
  "decided_by": "pi",
  "kind": "design_choice",
  "phase": "evaluation",
  "related_journal": [
    "jrn_01EXAMPLE"
  ]
}
```

`decided_by` is `pi`, `brain`, or `executor`. `kind` is `research_question`, `design_choice`, `decision`, or `operational`. `confidence` is one of `hypothesis`, `tested`, `verified`, `superseded`, `retracted`; there is no `confirmed`. Use `supersede_decision` to replace a decision so the chain stays linked. Submission sign-off is a `record_decision` with `decided_by: "pi"`, and nothing else stands in for it.

## 5. Experiments

### 5.1 Plan

```json
{
  "operation": "create_experiment",
  "project_id": "prj_01EXAMPLE",
  "title": "Timestamp completeness in two archived telemetry exports",
  "objective": "Measure missing timestamps in benign sensor records.",
  "hypothesis": "Both archived exports contain a timestamp on every record.",
  "protocol": "Freeze the two export hashes. Count missing timestamps per model and compare the number of rows with each manifest.",
  "conditions": [
    "archived benign telemetry"
  ],
  "variables": [
    "sensor model"
  ],
  "baselines": [
    "export manifest record counts"
  ],
  "metrics": [
    "fraction of records with a missing timestamp"
  ],
  "success_criteria": [
    "Both fractions are zero and both denominators match the manifests."
  ],
  "failure_criteria": [
    "A missing timestamp or a manifest mismatch is found."
  ],
  "created_by": "brain",
  "reason": "Implements dec_01EXAMPLE.",
  "repository_url": "https://example.org/lab/telemetry-quality",
  "commit_sha": "3f2a9c1",
  "working_tree_state": "clean"
}
```

Required: `title`, `objective`, `protocol`, `created_by`, `reason`. Plans are immutable versions; change one with `append_experiment_plan` (needs `expected_revision`). Experiment status moves with `transition_experiment` (`planned`, `active`, `completed`, `abandoned`).

Write the applicable evaluation criteria (data quality, comparison conditions, measurement limitations) into `success_criteria`, `failure_criteria`, `baselines`, and `metrics` here, before any run exists.

### 5.2 Run

```json
{
  "operation": "create_experiment_run",
  "project_id": "prj_01EXAMPLE",
  "experiment_id": "exp_01EXAMPLE",
  "plan_version": 1,
  "label": "Timestamp check for sensor model A",
  "runner": "local",
  "command": "python3 completeness.py --input archive/model_A.csv",
  "config": {
    "timestamp_column": "timestamp"
  },
  "commit_sha": "8c41d07",
  "working_tree_state": "clean",
  "created_by": "executor",
  "reason": "Mission mis_01EXAMPLE"
}
```

`runner` is `local`, `docker`, `cluster`, `manual`, or `import`. A run is bound to one plan version and cannot float to a newer one. Lifecycle: `transition_experiment_run` with `action` `start`, `succeed`, `fail`, or `cancel` and `expected_revision`. Run success means execution completed, not that a claim is supported.

### 5.3 Observation

```json
{
  "operation": "record_experiment_observation",
  "project_id": "prj_01EXAMPLE",
  "run_id": "run_01EXAMPLE",
  "name": "Missing timestamp fraction in model A export",
  "kind": "metric",
  "direction": "positive",
  "value_real": 0.0,
  "unit": "fraction of archived records",
  "sample_size": 800,
  "summary": "All 800 archived records for model A contain timestamps.",
  "uncertainty_note": "This is a census of this export. Future exports may differ.",
  "observed_at": "2026-11-20T16:05:00Z",
  "recorded_by": "executor"
}
```

`kind` is `metric`, `comparison`, `test`, `qualitative`, `failure`, or `artifact`. `metric`, `comparison`, and `test` need exactly one of `value_real` or `value_text`; `qualitative` and `failure` need `value_text`. `direction` is `positive`, `negative`, `inconclusive`, `neutral`, or `error`. Observations are append-only and do not change any claim's `evidence_status` on their own.

### 5.4 Evidence locator

```json
{
  "operation": "add_evidence_locator",
  "project_id": "prj_01EXAMPLE",
  "observation_id": "obs_01EXAMPLE",
  "source_kind": "artifact",
  "artifact_id": "src_01EXAMPLE",
  "locator_kind": "json_pointer",
  "locator_value": "/sensors/A/missing_fraction",
  "label": "results/model_A.json",
  "created_by": "executor"
}
```

`source_kind` is `artifact` (copies the registered artifact's hash) or `repository` (needs `repository_url`, `commit_sha`, `relative_path`, and a `content_hash`). `locator_kind` is `whole_artifact`, `page`, `line_range`, `table`, `table_cell`, `json_pointer`, `notebook_cell`, or `record`. Register a file first with `register_source` (`source_kind: "file"`, `registered_by`) to get a `src_...` id for `artifact_id`; path reads only work if the operator enabled host file roots.

For `repository` sources, supply an HTTPS repository_url, a 7–64 hex commit_sha, a safe relative_path and a 64-hex content_hash (bare SHA-256). Both `line_range` and `page` require `locator_start`. Bind the locator to the specific observation. Example with the actual MCP wrapper:

```json
{"args":{"operation":"add_evidence_locator","project_id":"prj_01EXAMPLE","observation_id":"obs_01EXAMPLE","source_kind":"repository","repository_url":"https://example.org/lab/measurements","commit_sha":"8c41d07","relative_path":"results/timing.csv","content_hash":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","locator_kind":"line_range","locator_start":2,"locator_end":8,"created_by":"brain"}}
```

### 5.5 From observation to supported claim

Observations become evidence for a claim through review, not by existing. Two common paths: stage an interpretation with `create_interpretation_candidate` (`source_type: "experiment_observation"`) and classify it with `triage_interpretation_candidate` (candidate `id`, `expected_revision`, `actor`, `target_entity_id` for the claim, `action: "classify_evidence"`, `evidence_role` `support`, `qualifier`, `counterevidence`, or `context`, `grounding_verified: true`); then record the scientific assessment with `review_claims` and an explicit `evidence_status` (`supported`, `partially_supported`, `inconclusive`, `contradicted`). `review_claims` with `action: "approve"` only confirms source grounding; it never sets scientific support by itself.

## 6. Claim scope

Read the current revision first:

```json
{"operation": "claim_scope", "project_id": "prj_01EXAMPLE", "id": "clm_01COVERAGE"}
```

Then append a reviewed contract:

```json
{
  "operation": "set_claim_scope",
  "project_id": "prj_01EXAMPLE",
  "claim_id": "clm_01COVERAGE",
  "expected_revision": 2,
  "actor": "pi",
  "reason": "PI directive jrn_01EXAMPLE limits the claim to the frozen exports.",
  "conditions": [
    {
      "kind": "dataset",
      "key": "export",
      "operator": "one_of",
      "value": [
        "archive-A",
        "archive-B"
      ]
    },
    {
      "kind": "metric",
      "key": "completeness",
      "operator": "described_by",
      "value": "presence of a timestamp on each record"
    }
  ],
  "extension_policy": "bounded",
  "allowed_extensions": [
    "hash-identical copies of the same exports"
  ],
  "prohibited_extensions": [
    "all sensor deployments",
    "later firmware versions"
  ],
  "falsifier_status": "applicable",
  "falsifier": "A record missing its timestamp in either archived export.",
  "uncertainty": "low",
  "review_status": "reviewed"
}
```

`conditions[].kind` is one of `dataset`, `population`, `platform`, `environment`, `threat_model`, `baseline`, `workload`, `metric`, `parameter`, `assumption`, `time_window`, `other`. `operator` is one of `equals`, `one_of`, `range`, `at_least`, `at_most`, `present`, `absent`, `described_by`. Reviewed `bounded` scope requires nonempty `allowed_extensions`. A `not_applicable` falsifier requires `falsifier_rationale`. A `reviewed` contract needs typed conditions, resolved `uncertainty` (not `unknown`), an `extension_policy` (`exact_only` or `bounded`), `prohibited_extensions`, and a resolved `falsifier_status` (`applicable` or `not_applicable`). `expected_revision` is 0 only when the claim has no scope yet. A stale revision is rejected, which is the point.

The `prohibited_extensions` list is what the prose skills use to catch overreach: "all sensor deployments" in a draft sentence about this claim is a science-layer finding.

## 7. Missions and reports

### 7.1 Create

```json
{
  "operation": "create_mission",
  "project_id": "prj_01EXAMPLE",
  "objective": "Measure timestamp completeness on the two archived exports and record the denominators.",
  "motivated_by_decision": "dec_01EXAMPLE",
  "context": "Plan exp_01EXAMPLE v1. The two frozen CSV files and manifests are the inputs.",
  "acceptance_criteria": "The script reproduces results/model_A.json and results/model_B.json from the two archived exports.",
  "scope_boundaries": "Use the supplied read-only CSV snapshots. Keep all writes in the output workspace.",
  "executor_target": "claude_code",
  "executor_model": "opus",
  "workspace_ref": "https://example.org/lab/telemetry-quality",
  "base_commit_sha": "3f2a9c1",
  "linked_experiment_id": "exp_01EXAMPLE",
  "session_ref": {
    "tool": "claude_code",
    "session_id": "6f1c2d9e-0000-4000-8000-EXAMPLE00001"
  },
  "tags": [
    "telemetry",
    "evaluation"
  ]
}
```

`executor_target` is free text (`codex`, `claude_code`, `antigravity`, `human`). `base_commit_sha` is where the work starts, 7 to 64 hex characters. `session_ref` is `{tool, session_id}` and can be added later with `update_mission` once the executor reports its id. `depends_on` and `checkpoint_triggers` are plain strings on create.

Before dispatch, read negative knowledge:

```json
{"operation": "mission_guard", "project_id": "prj_01EXAMPLE", "id": "mis_01EXAMPLE"}
```

### 7.2 Report

**`submit_report` is terminal.** On the first accepted report Core sets mission `status='complete'`. An identical retry is idempotent; a differing subsequent report is rejected. Core rejects reports on blocked or cancelled missions. For an executor exit of `partial`, `blocked` or `failed`, do not call `submit_report`. Save progress via `record_note`, `update_mission_status` or `submit_checkpoint`. Preserve the session ID and resume (`claude --resume <SID>` or `codex exec resume <THREAD_ID>`) after recovery. Only submit when the mission is genuinely ready to close. New work after closure needs a follow-up mission.

Without RKA MCP access (for example Claude `--safe-mode` or a sandboxed Codex configuration), the executor returns `rka_run_ids: []` and `rka_observation_ids: []`. After inspecting raw artifacts, the Brain calls `create_experiment_run`, records the actual run transitions, calls `record_experiment_observation` and `add_evidence_locator`, and uses the resulting project IDs in the closing report. Reconcile existing records before retrying.

```json
{
  "operation": "submit_report",
  "project_id": "prj_01EXAMPLE",
  "mission_id": "mis_01EXAMPLE",
  "summary": "Measured both frozen exports and checked the row counts against the manifests.",
  "findings": [
    "Neither archived export contained a missing timestamp (obs_01EXAMPLE, obs_01EXAMPLE2)."
  ],
  "anomalies": [
    "An earlier export was replaced before the analysis. Its checksum was excluded."
  ],
  "questions": [
    "Should future export dates be assessed separately?"
  ],
  "commit_sha": "8c41d07",
  "modified_files": [
    "completeness.py",
    "results/model_A.json",
    "results/model_B.json"
  ],
  "run_ids": [
    "run_01EXAMPLE",
    "run_01EXAMPLE2"
  ],
  "observation_ids": [
    "obs_01EXAMPLE",
    "obs_01EXAMPLE2"
  ],
  "artifact_refs": [
    {
      "path": "results/model_A.json",
      "artifact_id": "src_01EXAMPLE",
      "content_hash": "sha256:9b1f0c3e5a7d2b4c6e8f0a1b3c5d7e9f9b1f0c3e5a7d2b4c6e8f0a1b3c5d7e9f",
      "description": "Missing timestamp fraction for model A"
    }
  ],
  "executor_meta": {
    "tool": "claude_code",
    "model": "opus",
    "session_id": "6f1c2d9e-0000-4000-8000-EXAMPLE00001",
    "exit_status": "completed",
    "commands_run": [
      "python3 completeness.py --input archive/model_A.csv",
      "python3 completeness.py --input archive/model_B.csv"
    ]
  },
  "recommended_next": "Independent Codex audit of both runs."
}
```

Reconcile task states with `update_mission_status` before submitting; a completed mission with open tasks returns `consistency_warnings`. Every `run_ids` and `observation_ids` entry must exist in the project, or the whole report is refused. The field-by-field mapping from the executor handoff is in [executor-dispatch.md](./executor-dispatch.md), section 6.

Read back with `{"operation": "report", "project_id": "prj_01EXAMPLE", "id": "mis_01EXAMPLE"}` (the id is the mission id).

## 8. Execution audits

```json
{
  "operation": "record_execution_audit",
  "project_id": "prj_01EXAMPLE",
  "target_type": "experiment_run",
  "target_id": "run_01EXAMPLE",
  "auditor_actor": "executor",
  "auditor_tool": "codex",
  "verdict": "verified_with_caveats",
  "summary": "Independently counted timestamps and rows in both frozen CSV files. The result applies only to those snapshots.",
  "checks": [
    {
      "dimension": "reproducibility",
      "status": "pass",
      "note": "The frozen input hashes match the manifests."
    },
    {
      "dimension": "metric_correctness",
      "status": "pass",
      "note": "Recomputed missing fields divided by archived records."
    },
    {
      "dimension": "scope_alignment",
      "status": "pass",
      "note": "Only the two specified exports contributed rows."
    }
  ],
  "evidence_locators": [
    "elc_01EXAMPLE"
  ]
}
```

`target_type` is `mission`, `experiment_run`, or `experiment_observation`. `verdict` is `verified`, `verified_with_caveats`, `disputed`, or `failed`; only the first two pass. `checks[].dimension` is `reproducibility`, `data_leakage`, `baseline_fairness`, `metric_correctness`, `scope_alignment`, or `other`; `checks[].status` is `pass`, `warn`, `fail`, or `not_checked`. Audits are append-only. RKA derives `independent` on read: true when `auditor_tool` differs from every recorded executor of the work, false when it matches one (loosely, so `claude` matches `claude_code`), null when either is missing.

History:

```json
{"operation": "execution_audits", "project_id": "prj_01EXAMPLE", "filters": {"target_type": "experiment_run", "target_id": "run_01EXAMPLE"}}
{"operation": "execution_audits", "project_id": "prj_01EXAMPLE", "filters": {"verdict": "disputed"}, "limit": 20}
```

## 9. Change tracking and impact review

```json
{"operation": "changes_since", "project_id": "prj_01EXAMPLE", "cursor": 1842, "limit": 100}
{"operation": "staleness_impact", "project_id": "prj_01EXAMPLE", "id": "obs_01EXAMPLE", "filters": {"max_depth": 3}}
{"operation": "provenance", "project_id": "prj_01EXAMPLE", "id": "clm_01COVERAGE", "filters": {"direction": "backward", "max_depth": 3}}
```

Process each page and pass `next_cursor` to the next call until `has_more == false`. Persist the processed cursor after applying each page so a retry resumes safely. Store the last `changes_since` cursor in the Authoring IR so each session picks up exactly what changed. `staleness_impact` walks only dependent links, so it answers "what rests on this". Use `flag_stale` (`staleness` `yellow` or `red`) when a record should be marked, and `resolve_stale` to record an audited disposition. Neither touches manuscript text; impact review on the document side follows the [Authoring IR guide](./authoring-ir-guide.md).

## 10. Other reads used by the suite

| Operation | Use |
|---|---|
| `search` | 2 to 4 keyword terms across journal, decisions, literature, clusters |
| `entity` | Fetch one record by id (`jrn_`, `dec_`, `lit_`, `mis_`, `clm_`, `ecl_`, `chk_`) |
| `claims` / `clusters` / `research_map` | Browse claims and evidence clusters by research question |
| `evidence` | Structured evidence for a research question id |
| `experiments` / `experiment_runs` / `experiment_observations` | Plan, run, and observation history; pass `id` for detail |
| `collect_report_context` | Node set for a report; always pass 3 to 5 `angle_queries` in `filters` |
| `mission` | A mission by id, or the current active one |
| `journal` | Recent notes, logs, directives with filters |

## Lightweight handoff between agents

Use a project journal handoff when responsibility changes for an evidence-backed writing task. Keep drafts, voice samples, private judgments and detailed change reports in the authorized manuscript workspace. A local copyedit by one agent needs no Core round-trip.

1. **Coordinator prepares the handoff.** Use `rka_execute(record_note)` with explicit `project_id`, `source: "brain"`, `type: "note"`, a stable `request_id` for this write, and a short `summary`. In `content`, name the objective, target file with immutable revision or digest, bounded claim IDs/current scope revisions, observation IDs and locators, one open question, `return_to: "Coordinator"`, and the requested return. For a drafting/Maker handoff, include `approved_meaning` and link existing decisions with `provenance.related_decisions`. For a **Blind Checker** handoff, prepare a **stripped packet** omitting `approved_meaning`, `chosen`, `rationale`, author conclusions, and earlier judgments; withhold `related_decisions` from the checker's view. Obtain the resulting `jrn_…` ID. Never manufacture missing IDs or store raw manuscript paragraphs in notes.
2. **Receiver resumes from the pointer.** Give the Maker the project ID, handoff journal ID, approved target revision, and file access; give a Blind Checker only the stripped packet, file target/revision, and claim/observation/locator IDs (never author judgments or decision rationale). Read `rka_query(entity, project_id, id=<handoff_id>)` (reading only the stripped packet fields if blind) and `claim_verification_pack` for the named claims. An `obs_…` is available through the pack's evidence and locator entries; the general `entity` reader accepts only its documented entity prefixes. If the file, claim scope, or evidence has changed, fetch the affected records and rebind the target before using them. If a headless client lacks MCP, the Coordinator exports just that role-scoped packet and records who performed each check.
3. **Link the outcome back.** At handback, use `record_note` with the actual actor and a new request ID. Put `reply_to=<handoff_id>` in its content and tag the note `handoff-<handoff_id>`. Record changed target revision, finding/receipt location, which question was answered, and what remains. The Coordinator reads linked replies with `journal` and `filters.tags: ["handoff-<handoff_id>"]`, resolves `related_decisions`, and writes a linked disposition when a material finding is resolved. Ordinary word choices stay in the local patch. A fresh agent uses `entity` to read matching notes in full. These are application-level links via stored tags and journal IDs; use native `related_journal` on a decision when there really is a research decision.
4. **Resume safely.** Repeat identical retries with the same request ID. Keep earlier notes and append changed evidence under a new request ID. Core stores state; the Coordinator launches the agent. Open a mission only for work needing formal assignment, experiment provenance or resumable checkpoints. Use `submit_report` only on verified closure of that mission. If the backend is unavailable, keep a local pending handoff with its request ID and reconcile it when Core returns; report the pending state.

A minimal exchange might name “archived-meter results, paragraph 2, r8; use reading-level missingness in the two recorded devices; source = frozen CSV row groups A and B; verify the pooled denominator; return a patch path and any unsupported attribution.” The receiver can write natural paragraphs from that record without restating the research ledger in the manuscript.
