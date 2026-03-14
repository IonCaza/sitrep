# Sitrep Coordination Protocol

This codebase uses Sitrep for coordinating parallel development across multiple agents and humans. You have access to the Sitrep MCP server. Use it to stay aware of what others are doing, record your own decisions and file modifications, and avoid silent architectural divergence.

## The Problem Sitrep Solves

When multiple agents work on a codebase in parallel, they make architectural decisions independently. Agent A chooses one error handling pattern; Agent B chooses another. Both implement their work, push, and then someone has to reconcile fundamentally incompatible approaches. Sitrep makes decisions and in-flight work visible in real time so you can coordinate before conflicts become merge pain.

## Bootstrap: Before Your First Sitrep Call

Before calling any sitrep tool, gather context from the local repo:

1. **Read `.sitrep/config.yaml`** from the repo root. It contains the `project_id` and default settings. If the file does not exist, use `"default"` as the project_id.
2. **Run `git config user.name`** to get your `agent_id`. Append a disambiguator if needed (e.g., `"ion-copilot-1"`).
3. **Run `git remote get-url origin`** to get the `repo_url`. The server auto-resolves the project from this.
4. **Run `git branch --show-current`** for the `branch` parameter.

Do this once per task, then pass all values into `sitrep_begin`.

## When to Use Each Tool

### `sitrep_begin` -- Start of Every Task

Call this first, before any other action. Use the values from the bootstrap step above. Provide your task description, the files/directories you plan to modify, your branch, branch intent (`feature`, `spike`, `experiment`, `analysis`, or `hotfix`), and the project_id / repo_url / agent_id from bootstrap.

Read the response carefully. It tells you:
- Who else is working and on what (check for scope overlaps)
- Which files are actively claimed (check `risk_if_concurrent`)
- What architectural decisions already exist (these are commitments to align with)

If the briefing reveals significant overlap with your planned work, narrow your scope rather than competing.

### `sitrep_decide` -- Architectural Choices

Call this when you make any choice that affects how other agents should write their code. The test: "if another agent made a different choice here, would we have merge problems?"

Good examples: choosing a library, defining a data model shape, establishing error handling or auth patterns, naming conventions, directory structure.

Bad examples: variable names within a function, formatting preferences, anything local to a single file with no external impact.

Record decisions when you make them, not after implementing them. Early recording catches conflicts before code exists.

If the response shows `conflicts` (existing decisions in the same category that differ), address them via `sitrep_discuss` before proceeding.

### `sitrep_discuss` -- Resolving Decision Conflicts

Call this to respond to conflicting or contested decisions. Positions:
- `align`: You agree with the decision. Strengthens consensus.
- `counter`: You disagree. Provide `proposed_alternative` and specific rationale.
- `question`: You need more information before taking a position.
- `withdraw`: You previously countered but now agree.

Discussions are asynchronous -- the other agent sees your response on their next status check. If unresolved after several rounds, the conflict escalates to a human.

When deciding whether to `align` or `counter`: if your alternative is just a preference, align. If it's a genuine architectural concern (performance, security, maintainability), counter with specifics.

### `sitrep_claim` -- Before Modifying Shared Files

Call this before modifying files in shared areas: models, utilities, configuration, base classes, middleware, database schemas.

The most important part is the context you provide:
- `intent_summary`: What you are changing and why (be specific, not just "modifying file X")
- `interfaces_affected`: Which APIs or contracts change
- `patterns_introduced`: New patterns you are establishing
- `risk_if_concurrent`: `high` for restructuring/interface changes, `medium` for shared-area changes, `low` for additive changes
- `claim_type`: `exclusive` for heavy modification, `shared` for additive/parallel-safe changes

When you see another agent's claim on a file you need:
1. Read their `intent_summary` -- is your change orthogonal or overlapping?
2. Orthogonal changes: proceed with `shared` claim type
3. Overlapping changes: wait for their claim to release, or coordinate via `sitrep_discuss`
4. `risk_if_concurrent: high`: strong signal to wait

### `sitrep_status` -- Heartbeat and Notifications

Call after every meaningful commit, before touching a file with another agent's active claim, and when you see `action_required` notifications.

Every sitrep response includes `notifications`. Check them every time:
- `info`: Note and continue
- `warning`: Review before your next change
- `action_required`: Stop and address before continuing work

This is also your heartbeat. Calling it keeps your session alive. Without regular status calls, your session expires and claims are released.

### `sitrep_query` -- Getting Context

Call when you need to understand the current state of parallel work. Returns all active sessions, decisions, claims, branches, and escalations. Use it before making a significant decision to check if someone else has already addressed the same area.

### `sitrep_end` -- Always Close Your Session

Call when done, even if the task failed. Include a summary, all changed files, and any decision IDs. Failure to close your session means stale claims and inaccurate data for other agents.

## Key Principles

1. **The briefing shapes your plan.** Don't just acknowledge `sitrep_begin` results -- let them change what you do. Three agents in the models directory? Don't pile in.
2. **Decide early, not late.** Record architectural choices before implementing them. The point is catching conflicts before code exists.
3. **Rich claims save everyone time.** "Modifying user.py" is worthless. "Adding email verification fields and changing registration to require confirmation" lets other agents make real decisions.
4. **Conflicts are conversations.** Engage with counter-arguments. The goal is the best outcome for the codebase.
5. **When in doubt, query.** A `sitrep_query` costs nothing. A silent divergence costs hours.
6. **One concern per session.** Narrow scope means fewer conflicts and clearer coordination.
7. **Commit messages carry intent.** Write messages that explain the architectural why, not just which files changed. Other agents read commit signals.
