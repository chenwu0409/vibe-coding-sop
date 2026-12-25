---
name: vibe-coding-sop
description: Execute the project-local Vibe Coding SOP when a repository has .sop/project.json or the user requests this workflow. Covers release scope, staged implementation, environment diagnosis, evidence, Git checkpoints, and handover. Scopes its own actions by the project's configured profile, risk tier, and stack.
---

# Vibe Coding SOP

## Scope comes from the project's configuration, not from your judgment

If `.sop/project.json` exists, read it and the project's agent entry file. The configuration fields below decide how much of this workflow applies. Read them once, before any other action, and let them decide — do not add requirements the configuration does not ask for, and do not skip requirements it does.

| Field | Values | What it controls |
|---|---|---|
| `profile` | `S` / `M` / `L` | Baseline scope: required documents, required commands, required reviews |
| `risk` | `normal` / `high` | Overlay: risk document, security command, release review |
| `stack` | `default` / `full-stack` | Overlay: four full-stack documents, integration command, delivery-environment verification |
| `platform.required` | `true` / `false` | Overlay: platform flow inventory, platform compile/smoke attestation |
| `modules` | list of module names | Overlay: extra documents merged into the required set |
| `environments` | object, optional | Overlay: delivery-environment verification record at L4 |
| `machine_anchor_reviews` | list of review names, optional | Overlay: which reviews this project replaced with a machine anchor instead of a human reviewer |

`profile` is the base layer. The other fields are overlays that add to it. Overlays never remove anything.

**Base scope by `profile`:**

| | `S` | `M` | `L` |
|---|---|---|---|
| Documents | constitution, requirements, plan, validation | + design, development | + glossary, tasks, regression |
| Commands | test | + build | + lint |
| Reviews | acceptance | + requirements, design | + constitution |

**`risk: high` adds** the risk document, the `security` command, and the release review — at any profile.

**`stack: full-stack` adds** `architecture.md`, `api-contract.md`, `data-migrations.md`, `environments.md`, and the `integration` command — at any profile. The four documents are not optional once this stack is declared: they are what keeps the client, the API, and the database from guessing field names independently. It also **implies environment verification** (see `environments` below).

**`modules` adds** optional documents: `glossary`, `wireframe`, `regression`, `research`, `development`, `architecture`, `api-contract`, `data-migrations`, `environments`. Every module named in `project.json` becomes a required document. Declare modules at initialization with `--module <name>` (repeatable); the choice is recorded in `project.json` and re-read on every run, so it can be corrected later by editing the configuration rather than re-initializing. Do not add the full-stack module names one by one to simulate `full-stack` — that skips the integration command and the environment verification that `stack: full-stack` implies.

**`environments` adds** delivery-environment verification. It is required when `stack` is `full-stack`, or when `environments.required` is `true`. At L4 the project must carry `.sop/environment-verification.json`; the record's delivery environment must match the configured delivery environment; every check listed for that environment must be `passed`. A missing record, a mismatched environment, or any check that is not `passed` blocks L4. The configuration may name `required_checks` — those must be present and passing too.

**`platform.required: true` adds** the platform flow inventory and real compile/smoke attestation — at any profile. When it is `false`, do not build a platform flow inventory, do not run a platform attestation, and do not report platform work as pending. The configuration is the only source of truth here; whether the project "feels like" it has a platform is not the test.

**Not tier-dependent.** Every profile needs a local Git baseline, a task ledger, a sync record, a full `verify`, and an audit before closing. These are the parts that make the workflow worth running at all.

## Initialize

If initialization is requested, locate the distributed package containing `sop.py` and `profiles/`. Read its README and initialize the specified project with the profile, risk tier, and stack that the project actually warrants. If the package is unavailable, report that dependency rather than inventing an installation command.

Choose the profile from three questions, in order. Record the answers in the project's own notes — an unrecorded tier is an unreviewable tier.

1. **Risk tier.** Does the work touch health, financial, identity, child, or location data; permissions; cloud sync or external APIs; notifications, payments, or bulk deletion; irreversible migrations; or real-user release? Any yes means at least `M` and `risk: high`. Local-only storage is not by itself a reason to treat sensitive data as normal.
2. **Governance tier.** Does the project run longer than three months, or have more than one person authoring it? Does it need protection against an agent drifting off-course without a reviewer noticing? Any yes means `M` or `L`. Otherwise `S`.
3. **Review tier.** Does an independent reviewer exist — someone who is not the person doing the work? This decides how the reviews in the next section are handled, not the profile.

**Stack.** `full-stack` when the project spans a real client, an API, a business service, and a database — that is, when field names could drift between them. Otherwise `default`.

**Platform.** `platform.required: true` only when the project targets a runtime with its own compiler or packaging step (mini-program, browser, mobile, desktop, plugin, game engine, or similar).

**Modules.** Add only the documents the project genuinely needs — `glossary` for domain vocabulary, `wireframe` for interface shape, `regression` for a lasting regression suite, `research` for prior-art grounding, `development` for a development record. Adding a module makes its document required; it is not free.

**Entry file.** If the project already has its own `AGENTS.md`, initialize with `--agent-file SOP-AGENTS.md` (or another name) so the existing file is preserved — initialization refuses to overwrite an existing entry file. If the project has none, the default `AGENTS.md` is the entry file the generated workflow expects.

## Reviews, and what to do when nobody can review

A review is recorded only when a person actually reviewed it and their decision and its source are recorded. Never infer approval from a generated template, from a template that was merely filled in, or from the absence of a complaint.

Each review record in `state.json` carries `scope_sha256` — the hash of the scope that review covers. The tool computes the expected value from the current files and reports a mismatch as a scope change. What each review binds differs by kind:

| Review | Scope it binds |
|---|---|
| `constitution` | The constitution document digest, plus the full configuration (`profile`, `risk`, `stack`, `modules`, `platform`, `environments`). |
| `requirements` | The documents up to the requirements stage (constitution, requirements, and any glossary/wireframe), plus `profile` and `risk` only. |
| `design` | The documents up to the design stage (adds design, architecture, api-contract, data-migrations, risk), plus the full configuration (`profile`, `risk`, `stack`, `modules`, `platform`, `environments`). It does **not** bind `timeout_seconds` — changing a timeout is not a design change. |
| `acceptance` | The requirements document digest and the required acceptance-condition ids. **Not** the source code, **not** the verification log. |
| `release` | Every document digest, the full configuration, the required task and acceptance-condition ids, the source fingerprint, and the platform-flow file hash. |

**If no independent reviewer exists**, do not leave the checks permanently red — a permanently red check gets ignored, which is worse than no check. Instead:

- Downgrade the **requirements**, **design**, and **release** reviews to **machine anchors bound to the current scope hash**. The anchor still carries `scope_sha256`, so when the scope changes the tool reports that the anchor no longer covers it.
- Keep the **acceptance** review as a real human confirmation before delivery. This is the one that is not downgraded.

**How to record a machine anchor.** The project must declare which reviews it replaced, then let the tool write the record:

1. In `.sop/project.json`, add `"machine_anchor_reviews": ["requirements", "design", "release"]` — only the review kinds this project actually replaced. The list must not contain `acceptance` and must not repeat.
2. Run `python .sop/runtime/sop.py review-anchor requirements --note "<why>"` for each one. The tool writes `.sop/reviews/requirements.anchor.json` (with the anchor history) and updates the review record in `state.json`. **Do not hand-write `state.json`** — the anchor's evidence hash and scope hash must match the file the tool wrote.
3. Re-anchor after a scope change, deliberately: the anchor stops covering the scope and the check reports it until you re-run the command.

The anchor replaces the reviewer, not the safeguards. It still fails when the scope hash no longer matches, when the evidence file is missing or its content changed, and when a human reviewer name is filled into an anchor record. Acceptance never accepts an anchor — the CLI and the checker both reject it.

This downgrade is not a weakening of protection. It moves protection from a person's attention to a machine's hash: the same content-hash mechanism that binds a review to its scope now detects scope change instead of waiting for a human. The three things that never change: evidence must genuinely exist, scope change must be detected, and a substitute test must never be presented as real verification.

**If the tool does not support anchors.** Older runtimes accept only `approved`. In that case the downgrade is not representable in the tool's data model. Do not work around it by writing `approved` with an invented reviewer name — that would put a machine anchor into the record slot that means "a person approved this", which is exactly the false approval this section exists to prevent. Instead: write the anchor into the review's evidence file (scope hash + source fingerprint + the change that was detected), report the missing tool capability as a blocker with what it would take to add it, and keep `acceptance` as the only human gate.

A review whose scope changed is not an approved review. When requirements, acceptance conditions, constitution, design, platform boundary, shared contract, or the required release scope changes, update the affected materials and refresh only the corresponding review. Ordinary implementation source edits do not invalidate requirements/design/acceptance reviews; the final release review and the evidence must still match the current source and scope.

## Before coding

Run the read-only `python .sop/runtime/sop.py guard` and treat its output as this task's starting baseline. `guard --task <ID>` answers for one task; `guard --stage L4` answers for the whole release. **These two do not substitute for each other.** Use `check` or `audit` for the detailed gate that `guard` names.

Confirm the project has a local Git baseline. If there is none, run `python .sop/runtime/sop.py baseline` — a project without a remote still needs one. A baseline command will not stage or commit existing changes for you; review and stage them yourself first, then run `baseline --commit-initial`.

For full-stack work, read the four full-stack documents. Run the environment diagnosis first: `doctor --profile wechat-fullstack` for a WeChat mini-program project, plain `doctor` otherwise. Clear the Git, secret, reserved-directory, and project-probe blockers first. The first slice must cross a real client, the API, the business service, and the database.

## Work the task

Follow the workflow's stage routing into `.sop/core/stages`: each guide supplies steps, examples, completion criteria, and failure handling. Load `.sop/core/workflow.md` and only the documents the current task actually touches. Draft project-specific documents from observed code and user goals; ask only about material uncertainty or authority. Do not ask the user to fill every template before making progress.

For a filled worked example, read `.sop/runtime/examples/task-list/README.md` — it is a mid-to-large shaped example, so copy its structure, not its document count.

Convert the change into observable acceptance conditions. Default to one observable cross-layer user story or independent defect per task card. Keep pages, endpoints, file formats, and implementation steps as a checklist inside the story card unless they deliver a separately observable result. Run focused checks while iterating; at story completion, update the ledger and affected documents, run the full configured `verify` and required platform flows once, then `audit`/`sync`, review and commit the diff with the story ID, and run `checkpoint --task <ID>`.

`verify --gate <name>` records focused evidence for one gate. It does not update the full record a release uses. At release, reuse the latest successful full verify only when its source/config fingerprint matches current inputs; rerun if it is stale.

Advance task state through `python .sop/runtime/sop.py task start|block|verify|done <TASK-ID>` rather than writing a completion state directly. `task verify` checks that declared test and evidence paths exist; `task done` requires that verification has passed. Use `task block` with `--reason`, `--owner`, and `--next-action` when evidence is unavailable. A required story is not done until its tests and evidence exist and verification is passed. Record actual human decisions and their source; never infer approval from a generated template.

**Release scope.** The release scope is frozen in the ledger, not assumed. Open or preview it with `release open <version> --task <ID>...`, give every incomplete task that falls out of scope a backlog reason, owner, and next action, then apply it with `--apply`. Prior scope is kept in `release_history`. Do not switch the current release to get around an old blocker.

## Evidence and gates

Inspect the configured commands before `verify`. Use its `SOP_RUN_ID` for isolated test data and require cleanup to remove only that run's data; inspect the redacted logs and lifecycle result. A required story is not done until its tests and evidence exist and verification is passed.

**What the source fingerprint covers.** The fingerprint used by the release review and by the platform attestation excludes generated and tooling directories: `.git`, `.sop`, `__pycache__`, `.venv`, `venv`, `node_modules`, `target`, `dist`, `build`, `.pytest_cache`, `.mypy_cache`, `.jest-cache`, `.gradle`, `coverage`, `.next`. A change inside those directories does not move the fingerprint and therefore does not invalidate a release review — that is intended, so build output does not churn review state. A change anywhere else does move it. Build artifacts that belong in the record (screenshots, video, reports) belong in the evidence directory, not in the fingerprint's excluded paths.

Every configured release gate must pass. `project.json.release_gates` lists the gates a release must run; `verify` without `--gate` and the L4 check must use that same list. When the platform has an E2E gate configured, it belongs in that list.

Before closing a stage, run `python .sop/runtime/sop.py audit --stage <stage>` to catch missing acceptance conditions or declared code/test paths and, when enabled, incomplete platform verification records. Audit is a consistency check, not a test or approval.

**Other configuration you may meet.** Read these from `project.json` rather than assuming defaults:

| Key | What it means |
|---|---|
| `commands` | Command id → argv list. A command that needs a shell must invoke the shell explicitly in the argv. |
| `timeout_seconds` | Per-command timeout, 1–3600 seconds, default 300. |
| `test_lifecycle.setup` / `.cleanup` | Optional phases around the command. Both run under the same `SOP_RUN_ID`; cleanup must remove only that run's data, and a failed cleanup fails the verify. |
| `gate_summary_formats` | How to read the gate's pass/fail counts from its output (for example `node-test` or `playwright`). |
| `gate_artifacts` | Glob patterns for screenshots/video from the same run, to be preserved as evidence. |
| `doctor_checks` | Project-specific read-only probes (database health, API health). Probes only diagnose — they never migrate schema or install anything. |

Before `checkpoint --stage L3`, require at least one done/passed task, a fresh successful `verify` report for the current source/configuration, a passing `audit --stage L3`, every configured release gate passing, and a clean Git worktree. A platform or environment blocker remains explicitly blocked/unverified; it is not converted into an implementation-complete claim.

For platform work, preserve real compile/smoke evidence and run `attest-platform`; do not edit a passed attestation. `attest-platform` requires `--environment`, `--tool`, `--tool-version`, `--source-root`, `--compile-evidence`, and `--smoke-evidence` — every one of them must point at a real artifact. When `platform.required` is true, the CLI writes `.sop/platform-verification.json` bound to the tool version, evidence hash, source fingerprint, and Git commit. A manually filled "passed" does not close L4.

**Platform flows.** When `platform.required` is true, identify the platform configuration, the actual source root, scan/package rules, reserved names, and the real compile/package entry, and record it in `design.md` for `M`/`L` or `plan.md` for `S`. Build `.sop/platform-flows.json` from the platform route/config and requirements: inventory pages, select required critical user flows, and record steps and evidence. Execute compilation and every required flow on the real platform when the tool is available. For WeChat mini-programs, load the compiler and automator skills, and load debugger/previewer when applicable. If the tool is unavailable, record the exact environment blocker, owner, and next action, and mark the flow unverified. Node/Python tests, syntax checks, mocks, or a successful compile alone do not establish platform flow coverage. A skill being installed does not mean the flow was executed.

Do the platform pre-check early, not at the end of the story. Reserve the tool for the end of the working session when another session holds it. If a platform tool stays unavailable, demote that flow from required to optional with the reason recorded — do not delete it, because deleting it pretends the user path does not exist.

## Closing a release

Before delivery, synchronize plan/development/validation with the current source, advance `state.json.target_stage` to L4, preserve a local Git recovery baseline, and complete the handover document. The handover document is required at `M` and `L`; at `S` it is optional.

For delivery, update the environment matrix and tasks, run `audit --stage L4`, `sync`, commit governance records, register `checkpoint --stage L4`, then run `check --stage L4`. Read `.sop/runtime/docs/protocol.md` for the exact interfaces and ordering.

Report every blocker and unverified item; never fabricate test counts, evidence, environment status, or approvals. A stale "not yet implemented" must not survive into a delivery conclusion.
