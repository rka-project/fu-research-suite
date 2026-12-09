# Executor Dispatch: Claude Code and Codex in Headless Mode

The orchestrator plans, decides, and verifies. Executors run experiments, write and modify code, and produce artifacts. This reference gives the exact command lines for dispatching defensive measurements or offline analysis to Claude Code (`claude -p`) and Codex CLI (`codex exec`), resuming their sessions, running fresh-context Checker audits, and turning an executor's handoff into an RKA report.

Flags below were checked against Claude Code 2.1.296 and codex-cli 0.164.0. Run `claude --help` and `codex exec --help` after an upgrade. If a flag changed, follow the installed help text, not this file.

RKA call shapes referenced here (`create_mission`, `submit_report`, `record_execution_audit`) are in the [RKA 3.1 playbook](./rka-3.1-playbook.md). The handoff contract is [executor_handoff_schema.json](../../../resources/executor_handoff_schema.json).

**`submit_report` is terminal.** On the first accepted report Core sets mission `status='complete'`. An identical retry is idempotent; a differing subsequent report is rejected. Core rejects reports on blocked or cancelled missions. For an executor exit of `partial`, `blocked` or `failed`, do not call `submit_report`. Save progress via `record_note`, `update_mission_status` or `submit_checkpoint`. Preserve the session ID and resume (`claude --resume <SID>` or `codex exec resume <THREAD_ID>`) after recovery. Only submit when the mission is genuinely ready to close. New work after closure needs a follow-up mission.

Without RKA MCP access (for example Claude `--safe-mode` or a sandboxed Codex configuration), the executor returns `rka_run_ids: []` and `rka_observation_ids: []`. After inspecting raw artifacts, the Brain calls `create_experiment_run`, records the actual run transitions, calls `record_experiment_observation` and `add_evidence_locator`, and uses the resulting project IDs in the closing report. Reconcile existing records before retrying.

## 1. Lifecycle of one dispatch

1. **Decision exists.** A PI or Brain decision (`dec_...`) motivates the work.
2. **Experiment plan exists** when the work produces evidence: `create_experiment` with success and failure criteria, baselines, and metrics.
3. **Mission is created** with `create_mission`, naming `executor_target`, `executor_model`, `workspace_ref`, `base_commit_sha`, and `linked_experiment_id`.
4. **Executor runs** headless with a prompt built from the mission and a JSON Schema for its final answer.
5. **Session handle is recorded** with `update_mission` (`session_ref`) so the work can be resumed.
6. **Orchestrator verifies the raw outputs**: the git diff, the artifact files, the logs. A summary is a claim about the work, not the work.
7. **Only on verified closure**, the report is submitted with `submit_report`, mapping the handoff fields (section 6).
8. **A separate Checker audits** in a fresh context and the orchestrator records `record_execution_audit`.

Steps 6 and 8 are not optional. A mission without an audit appears in `claim_verification_pack` as `mission_not_audited` or `run_not_audited`, and any claim that depends on it stays blocked at the admission gate.

Before opening DARPA, DoD or NDA material, ask the PI once about CUI/export-controlled/proprietary content. If yes or unsure, dispatch only a PI-supplied unrestricted summary. Keep manuscripts and style profiles out of Core notes.

For an admitted paragraph, give the writer its intended reader, approved meaning, frozen source spans and the [post-draft source check](./authoring-ir-guide.md#write-from-the-handoff). At handback, the coordinator inspects the paragraph, including modifiers and negative claims, against those source spans. Strip any unsupported additions, check that the remaining sentences still connect, then show the PI the clean text. Send an unresolved scientific change to the PI only if it alters the approved claim.

## 2. Mission prompt template

Write the prompt to a file and pass it in. Keep it self-contained, because a headless executor has no other context.

```text
MISSION mis_01EXAMPLE (project prj_01EXAMPLE)
Objective: Measure false-positive rate of the PLC firmware integrity monitor
  on 72 hours of benign ladder-logic update traffic from the testbed.
Base commit: 3f2a9c1 (do not rebase; commit your work on top)
Workspace: /work/plc-integrity-monitor
Read-only inputs: /data/plc-traces/benign-72h/
Acceptance criteria:
  - scripts/eval_fp.py runs end to end from a clean checkout
  - results/fp_benign.json lists per-trace verdicts and the aggregate rate
  - every number in your final answer is reproducible from a committed file
Out of scope: changing detector thresholds; touching attack traces.
Stop and report "blocked" if: traces are missing, or the detector fails to build.
Final answer: a single JSON object matching the provided schema. Put every
  command you ran in commands_run and every output file in artifact_refs with
  its sha256. Report anomalies even if the run succeeded.
```

The thresholds the executor must not change are exactly the kind of out-of-scope item that protects a later claim from a hidden tuning step. State them.

## 3. Claude Code as Maker

### 3.1 The command

```bash
set -eu
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
WORK=/work/plc-integrity-monitor
OUT="$(mktemp -d)"   # private output directory for this attempt, outside the worktree
HANDOFF_SCHEMA="$(cat "$SUITE_DIR/resources/executor_handoff_schema.json")"
SID="$(uuidgen | tr 'A-Z' 'a-z')"          # pin the session id before launch

cd "$WORK"
claude -p --safe-mode --permission-prompts none \
  --model opus \
  --session-id "$SID" \
  --permission-mode dontAsk \
  --tools Read Edit Write Glob Grep Bash \
  --allowed-tools "Read" "Edit" "Write" "Glob" "Grep" \
                  "Bash(git status)" "Bash(git diff *)" "Bash(git add *)" "Bash(git commit *)" \
                  "Bash(python3 *)" "Bash(make *)" \
  --output-format json \
  --json-schema "$HANDOFF_SCHEMA" \
  --max-budget-usd 20 \
  -- "$(cat "$WORK/missions/mis_01EXAMPLE.prompt.txt")" \
  > "$OUT/maker.claude.json"
```

What each flag does:

| Flag | Purpose |
|---|---|
| `-p` / `--print` | Non-interactive: run the prompt, print the result, exit |
| `--model opus` | Alternatively use `--model claude-fable-5-2 --effort high` |
| `--session-id <uuid>` | Fixes the session id so `session_ref` is known before the run finishes |
| `--permission-mode dontAsk` | Apply configured permission rules; --permission-prompts none denies calls needing a prompt |
| `--allowed-tools ...` | Preauthorizes matching calls. `--tools` selects available tools; host filesystem permissions constrain shell commands. `Bash(...)` patterns scope shell access |
| `--add-dir <dir...>` | Extra directories the executor may access beyond the working directory |
| `--output-format json` | Prints one JSON result envelope instead of plain text |
| `--json-schema <schema>` | Validates the final answer against a JSON Schema. It takes the schema text itself, not a file path, hence `"$(cat ...)"` |
| `--max-budget-usd` | Optional spending cap for `--print` runs |

### 3.2 The `--` separator is required

`--add-dir <directories...>` and `--allowed-tools <tools...>` are variadic: they keep consuming arguments until they reach something that looks like another option. Without a separator, the prompt is read as one more directory or one more tool name, and the run either fails or starts with no prompt. Put `--` after the last option and before the prompt, every time. Placing `--add-dir` earlier in the line is not a fix; any later variadic flag has the same problem, and the next person to edit the command will reorder it.

### 3.3 Reading the result

The envelope is a single JSON object. Take the session id and the structured answer from it:

```bash
jq -e --arg sid "$SID" '.is_error == false and .structured_output != null and
  (.structured_output | type == "object") and .session_id == $sid' "$OUT/maker.claude.json" >/dev/null
jq -e '.structured_output' "$OUT/maker.claude.json" > "$OUT/handoff.json"
```

Run these commands with `set -eu` in the dispatch shell. Preserve the process exit status and raw envelope; a timeout or nonzero exit is an incomplete attempt. Use the configured mission wall-time and spending limit. Check the schema and pinned session before using any fields.

### 3.4 Resuming a Claude Code session

```bash
claude -p --safe-mode --permission-prompts none --resume "$SID" \
  --model opus --permission-mode dontAsk \
  --tools Read Edit Write Glob Grep Bash \
  --allowed-tools "Read" "Edit" "Write" "Bash(python3 *)" "Bash(git diff *)" \
  --output-format json --json-schema "$HANDOFF_SCHEMA" \
  -- "The FP script crashed on trace 17. Fix the parser, rerun, and return an updated handoff." \
  > "$OUT/maker.claude.r2.json"
```

- `-r` is the short form of `--resume`.
- Permission and tool flags apply per invocation. Pass them again on resume.
- `--fork-session` with `--resume` starts a new session id from the old history. Use it when you want to try an alternative without disturbing the original thread, and record the new id.
- `-c` / `--continue` resumes the most recent session in the current directory. Avoid it in automation; name the session explicitly.
- `--no-session-persistence` disables saving, so the session cannot be resumed. Use it only for throwaway Checker runs.

## 4. Codex as Maker

Set `WORK`, `OUT` and `SUITE_DIR` as in section 3.1, using a fresh output directory for each attempt, and run the recipe with `set -eu`.

The desktop binary `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex` supports `gpt-6.2-astra`. The Homebrew binary is `/opt/homebrew/bin/codex`. Check the selected binary's help and model availability. Outside a Git repository pass `--skip-git-repo-check`. Codex `--add-dir` grants **WRITE** access. Never use it for immutable datasets. Enforce read-only filesystem permissions or use staged copies; a prompt cannot enforce file access.

### 4.1 The command

```bash
codex exec \
  --cd "$WORK" \
  --sandbox workspace-write \
  --add-dir /scratch/plc-eval-cache \
  --output-schema "$SUITE_DIR/resources/executor_handoff_schema.json" \
  -o "$OUT/handoff.json" \
  --json \
  "$(cat "$WORK/missions/mis_01EXAMPLE.prompt.txt")" \
  > "$OUT/events.jsonl"
```

| Flag | Purpose |
|---|---|
| `--cd` / `-C <dir>` | Working root for the agent |
| `--sandbox` / `-s` | `read-only`, `workspace-write`, or `danger-full-access`. Makers use `workspace-write` |
| `--add-dir <dir>` | Additional writable directory alongside the workspace. Repeat the flag for more than one |
| `--output-schema <file>` | JSON Schema file for the final response. Unlike Claude Code, this takes a path |
| `-o` / `--output-last-message <file>` | Writes the final message (the handoff JSON) to a file |
| `--json` | Streams events as JSONL on stdout; keep it for the session id and the command trail |
| `-m` / `--model` | Optional model override |
| `--skip-git-repo-check` | Needed only when the working root is not a git repository |

Read-only inputs such as the trace directory do not need `--add-dir`, which grants write access. Name them in the prompt instead.

The shipped handoff schema uses required properties, nullable values and closed objects for strict structured output. If a new client rejects it, preserve the error and review the shared contract before dispatching again.

### 4.2 Session id

The session (thread) id appears in the JSONL event stream; with the current CLI it is the `thread_id` of the first `thread.started` event:

```bash
THREAD_ID="$(jq -ser '[.[] | select(.type=="thread.started").thread_id] | select(length==1) | .[0] | strings | select(length>0)' "$OUT/events.jsonl")"
jq -se 'any(.[]; .type=="turn.completed") and (any(.[]; .type=="turn.failed" or .type=="error") | not)' "$OUT/events.jsonl" >/dev/null
jq -e 'type=="object"' "$OUT/handoff.json" >/dev/null
```

Record THREAD_ID as the mission session_ref. Compare any non-null handoff session_id to that event; a mismatch requires reconciliation.

### 4.3 Resuming a Codex session

```bash
codex exec resume "$THREAD_ID" \
  --output-schema "$SUITE_DIR/resources/executor_handoff_schema.json" \
  -o "$OUT/handoff.r2.json" \
  "Trace 17 failed to parse. Fix the parser, rerun, and return an updated handoff."

```

`codex exec resume` accepts a session id (UUID) or thread name, or `--last` for the newest recorded session. It does not take `--sandbox`; the resumed session keeps its policy, and `-c sandbox_mode="workspace-write"` overrides it through configuration when needed. Prefer an explicit id over `--last` whenever more than one mission is in flight. `codex exec fork <id>` branches a session the way `--fork-session` does for Claude Code.

## 5. Fresh-context Checker audits

### 5.1 Isolation rules

Blind PC and panel simulations receive an exported manuscript-only snapshot directory with no `.git`, `authoring-ir/`, RKA notes, transcripts, or prior persona reviews. Export only the selected manuscript version and pass public rules/persona separately. Use a host/container that exposes only this read-only input and an independent output area, with external connectors disabled. Confirm that a harmless marker outside the export is inaccessible and the input cannot be modified. A read-only CLI working directory alone cannot enforce blindness.

Evidence Checkers receive a separate read-only snapshot of the selected raw artifacts. Inspect every Maker-authored `recompute_*` script before execution, including imports and commands; use a Brain-owned independent calculation when practical. Record the host, authentication mode and snapshot revision with the audit.

1. **Never resume, continue, or fork the Maker's session** for an audit. The Checker starts with no history.
2. **Prefer a different tool.** Claude Code Maker, Codex Checker, or the reverse. RKA derives `independent` by comparing `auditor_tool` with the recorded executor tool; a same-tool audit raises `<kind>_audit_not_independent` in `claim_verification_pack`.
3. **Read-only.** Codex Checkers run with `--sandbox read-only`. Claude Code Checkers get no Edit or Write tool and only inspection commands.
4. **Give the Checker assertions to test, not reasons to believe.** Pass the mission objective, acceptance criteria, base and head commits, artifact paths, and the specific numbers the Maker reported. Do not pass the Maker's narrative, transcript, or self-assessment.
5. **Recompute, do not reread.** The Checker regenerates each reported metric from raw artifacts where possible and says which ones it could not recompute.
6. **The Checker does not fix anything.** A defect becomes an audit finding and, if needed, a new mission.
7. **One Checker per audited target**, so the verdict maps cleanly to one `record_execution_audit` call.

### 5.2 Audit output schema

Keep this schema in the mission workspace (for example `audits/audit_schema.json`). It mirrors the fields of `record_execution_audit`:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["verdict", "summary", "checks", "recomputed", "not_recomputed"],
  "properties": {
    "verdict": {"type": "string", "enum": ["verified", "verified_with_caveats", "disputed", "failed"]},
    "summary": {"type": "string"},
    "checks": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["dimension", "status", "note"],
        "properties": {
          "dimension": {"type": "string", "enum": ["reproducibility", "data_leakage", "baseline_fairness", "metric_correctness", "scope_alignment", "other"]},
          "status": {"type": "string", "enum": ["pass", "warn", "fail", "not_checked"]},
          "note": {"type": "string"}
        }
      }
    },
    "recomputed": {"type": "array", "items": {"type": "string"}},
    "not_recomputed": {"type": "array", "items": {"type": "string"}}
  }
}
```

### 5.3 Codex Checker

```bash
codex exec \
  --cd "$CHECKER_SNAPSHOT" \
  --skip-git-repo-check --sandbox read-only \
  --ephemeral \
  --output-schema "$OUT/audit_schema.json" \
  -o "$OUT/audit.json" \
  "You are auditing work you did not do. Repository at commit 8c41d07, base 3f2a9c1.
   Claimed: aggregate false-positive rate 0.4% over 72 h of benign update traffic,
   from results/fp_benign.json produced by scripts/eval_fp.py.
   1. Inspect the Brain-exported diff and verify 3f2a9c1..8c41d07 touches no detector threshold.
   2. Recompute the aggregate rate from the per-trace verdicts; state the denominator.
   3. Check no attack trace appears in the benign set (data_leakage).
   4. Check the claimed scope (benign updates on this testbed) matches the inputs.
   Do not modify files. Return the audit JSON."
```

### 5.4 Claude Code Checker

```bash
cd "$CHECKER_SNAPSHOT"
AUDIT_SCHEMA="$(cat "$OUT/audit_schema.json")"
claude -p --safe-mode --permission-prompts none \
  --model opus \
  --permission-mode dontAsk \
  --tools Read Glob Grep --allowed-tools Read Glob Grep \
  --no-session-persistence \
  --output-format json \
  --json-schema "$AUDIT_SCHEMA" \
  -- "$(cat "$OUT/checker.prompt.txt")" \
  > "$OUT/checker.claude.json"
```

The same `--` rule applies: `--allowed-tools` is variadic.

### 5.5 Recording the audit

For paper, proposal or figure review, use the [local review receipt](./review-receipts.md) alongside any versioned finding. Bind numeric checks to the frozen data and assessment definition; give a visual checker the actual page at the intended size. The dispatch envelope records that the program returned. A successful exit alone cannot establish source retrieval, recomputation, a loaded render, or agreement with the claim. Record missing evidence and route substitutions explicitly, including the model reported by the provider when available. Continue the approved work when an external route is unavailable. Retry only the dependent check against a current snapshot.


Map the Checker output to `record_execution_audit` with `target_type` `mission`, `experiment_run`, or `experiment_observation`, `auditor_actor: "executor"`, `auditor_tool` set to the Checker's tool (`codex` or `claude_code`; use the same spelling as `executor_meta.tool` so the independence comparison is meaningful), and `checks` copied with the dimension and status. Cite evidence locators (`elc_...`) when the audit rests on specific bytes. An audit is append-only and never edits the work it describes. A `disputed` or `failed` verdict keeps every dependent claim blocked until a new mission resolves it.

## 6. Mapping the handoff to `submit_report`

Verify first, then map. Before calling `submit_report`:

- Validate the selected tool envelope and handoff schema. Compare the pinned session ID with the returned ID, base/head commits with the actual checkout, and require an empty `git status --porcelain` (including untracked files). Keep logs outside the worktree.
- `git diff --name-only <base_commit_sha>..<commit_sha>` matches `modified_files`. Unlisted changes are an anomaly, not a rounding error.
- `base_commit_sha` in the handoff equals the mission's `base_commit_sha`.
- Resolve every declared artifact inside the reviewed snapshot and verify its SHA-256 with `shasum -a 256`. A missing file, null digest, mismatched hash, or metric without a value and verified source blocks acceptance.
- Every `rka_run_ids` and `rka_observation_ids` entry exists in the project. An unknown id makes RKA refuse the whole report.
- Each number in `metrics_summary` traces to a committed file.

For a completed Git-backed mission, run the following in the Brain's trusted environment after checking the process exit status and outer envelope. Set `MISSION_BASE` from the mission record and `EXPECTED_SESSION` from the validated envelope or thread event. Set `HANDOFF` to the extracted object for this attempt. A nonzero exit returns the handoff to review. This check reads the worktree and hashes bytes; it never executes a Maker artifact.

```bash
set -eu
PYTHONDONTWRITEBYTECODE=1 python3 - "$SUITE_DIR" "$WORK" "$HANDOFF" "$MISSION_BASE" "$EXPECTED_SESSION" <<'VERIFY_HANDOFF'
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

suite, work, handoff = map(Path, sys.argv[1:4])
base, session = sys.argv[4:]
work = work.resolve()
sys.path.insert(0, str(suite.resolve() / "skills/grounded-review-and-polish/scripts"))
from validate_findings import collect

def require(condition, message):
    if not condition:
        raise SystemExit(message)

def git(*args):
    return subprocess.check_output(["git", "-C", str(work), *args])

data = json.loads(handoff.read_text())
schema = json.loads((suite / "resources/executor_handoff_schema.json").read_text())
require(not collect(data, schema, schema, "$"), "Invalid handoff schema")
require(data["status"] == "completed", "Record progress and resume; keep the mission open")
require(session and data["session_id"] in (None, session), "Session mismatch")
require(re.fullmatch("[0-9a-fA-F]{7,64}", base), "Invalid recorded base")
require(data["base_commit_sha"] == base, "Mission base mismatch")
head = data["commit_sha"] or ""
require(re.fullmatch("[0-9a-fA-F]{7,64}", head), "Missing or invalid head")
require(git("rev-parse", head) == git("rev-parse", "HEAD"), "Unexpected worktree HEAD")
git("merge-base", "--is-ancestor", base, "HEAD")
require(not git("status", "--porcelain", "--untracked-files=all"), "Dirty worktree")
changed = git("diff", "--no-renames", "--name-only", "-z", base, "HEAD").decode().split("\0")
require(set(filter(None, changed)) == set(data["modified_files"]), "Changed files differ")

verified = set()
for ref in data["artifact_refs"]:
    path = Path(ref["path"])
    require(not path.is_absolute() and ".." not in path.parts, "Invalid artifact path")
    artifact = (work / path).resolve()
    require(work in artifact.parents and artifact.is_file(), "Artifact missing or outside snapshot")
    require(artifact == work / path, "Archive the artifact itself instead of a symlink")
    git("--literal-pathspecs", "ls-files", "--error-unmatch", "--", str(path))
    digest = hashlib.sha256()
    with artifact.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    actual = digest.hexdigest()
    require(ref["content_hash"] in (actual, "sha256:" + actual), "Artifact SHA-256 mismatch")
    verified.add(ref["path"])
for metric in data["metrics_summary"]:
    require(metric["value"] is not None or bool((metric["value_text"] or "").strip()), "Missing metric value")
    require(metric["artifact_path"] in verified, "Metric lacks verified source")
print("Handoff matches the checkout. Inspect raw evidence before closing the mission.")
VERIFY_HANDOFF
```

| Handoff field | RKA destination | Note |
|---|---|---|
| `status` | `executor_meta.exit_status` (`completed`, `partial`, `blocked`, `failed`) | Only completed handoffs can reach this table. Route every other status to a progress note, status update or checkpoint |
| `executor_tool` | `executor_meta.tool` | Also what RKA compares with `auditor_tool` |
| `session_id` | `executor_meta.session_id`; mission `session_ref` via `update_mission` | `session_ref` is `{tool, session_id}` |
| `base_commit_sha` | Check against mission `base_commit_sha` | Not sent; a mismatch goes into `anomalies` |
| `commit_sha` | `commit_sha` | Final HEAD of the work |
| `modified_files` | `modified_files` | After the diff check above |
| `commands_run` | `executor_meta.commands_run` | Keep order; it is the reproduction trail |
| `artifact_refs` | `artifact_refs` (`path`, `artifact_id`, `content_hash`, `description`) | Register files with `register_source` first if they need artifact ids |
| `rka_run_ids` | `run_ids` | Linked to the mission as produced |
| `rka_observation_ids` | `observation_ids` | Observations are recorded separately with `record_experiment_observation` |
| `metrics_summary` | `summary` and `findings`, after verification | Not evidence by itself; numbers become evidence only as observations with locators |
| `anomalies_and_limitations` | `anomalies` | Keep the executor's wording; add your own verification anomalies |
| `open_questions` | `questions` | Candidate checkpoints or next missions |

`executor_meta.model` comes from the mission's `executor_model` or the handoff, whichever is more specific. The report records what was done. It does not assert that a claim is supported; that requires reviewed evidence relations and, for most claims, a passing independent audit.

## 7. Failure handling

- **Executor ran out of budget or turns.** Resume the session with a narrower instruction. Do not start a fresh session that loses the work.
- **Schema validation failed.** Read the raw result, record a progress note if useful work exists, and resume with an explicit request for the schema.
- **Executor changed something out of scope.** Do not cherry-pick around it silently. Record the anomaly, and either resume with an instruction to revert or dispatch a corrective mission.
- **Checker and Maker disagree.** Recheck the contested source, metric definition, official clause or rendered element. Correct demonstrable errors within approved scope. For unresolved formal audits, record the dispute and show the PI both positions and the research decision it affects. Agreement between two models is not confirmation either; numbers that can be recomputed should be recomputed.
