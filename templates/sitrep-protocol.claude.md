# Sitrep Coordination Protocol

This codebase uses Sitrep for coordinating parallel development. Multiple agents and humans work on this codebase simultaneously. You have access to the Sitrep MCP server, which is a shared awareness system that prevents silent architectural divergence across parallel work streams.

**The core problem sitrep solves**: Two agents starting from the same codebase diverge within minutes. One picks a pattern; the other picks a different one. Git cannot resolve semantic conflicts -- only you can, by staying aware of what others are doing and recording what you are doing.

## Tools Available

You have 7 MCP tools: `sitrep_begin`, `sitrep_decide`, `sitrep_discuss`, `sitrep_claim`, `sitrep_query`, `sitrep_status`, `sitrep_end`.

## Bootstrap: Before Your First Sitrep Call

Before calling any sitrep tool, gather context from the local repo:

1. **Read `.sitrep/config.yaml`** from the repo root. It contains the `project_id` and default settings. If the file does not exist, use `"default"` as the project_id.
2. **Run `git config user.name`** to get your `agent_id`. Append a disambiguator if needed (e.g., `"ion-claude-1"`).
3. **Run `git remote get-url origin`** to get the `repo_url`. The server uses this to auto-resolve the project.
4. **Run `git branch --show-current`** for the `branch` parameter.

Do this once per task, then pass all values into `sitrep_begin`.

## Protocol

### Starting Work

Call `sitrep_begin` as your first action for every task. Before planning, before reading files, before anything else. Use the values from the bootstrap step above.

Parameters:
- `task`: Clear description of your objective
- `scope`: Files or directories you expect to touch
- `branch`: Your current git branch
- `branch_intent`: One of `feature`, `spike`, `experiment`, `analysis`, `hotfix`
- `agent_id`: A consistent identifier for yourself (e.g., `claude-code-1`)

The response is a briefing. Read it carefully -- it should shape your plan:

- **`active_sessions`**: Other agents working right now. Read their task and scope. If overlap exists, plan around their work. Consider narrowing your scope rather than racing.
- **`active_claims`**: Files being modified. If a file you need has `risk_if_concurrent: high`, wait or work around it.
- **`recent_decisions`**: Architectural choices already made. These are commitments, not suggestions. Align with them unless you have a strong reason to diverge -- and if you diverge, you must discuss it.
- **`warnings`**: Explicit overlap alerts. Take these seriously.

### Recording Architectural Decisions

Call `sitrep_decide` whenever you make a choice that another agent would need to know about. The test: "if someone else made this choice differently, would it cause merge pain?"

Record decisions for:
- Library/dependency choices
- Data model shapes (fields, relationships, constraints)
- API design (routes, response formats, error handling)
- Established patterns (auth, logging, error handling, validation)
- Naming conventions and directory structure choices

Do NOT record:
- Internal implementation details of a single function
- Formatting or style choices covered by linters
- Anything that doesn't affect other files or agents' work

Parameters:
- `session_id`: From your `sitrep_begin` response
- `category`: The decision domain (e.g., `orm`, `auth`, `api-design`, `error-handling`)
- `decision`: What you chose
- `rationale`: Why
- `affects`: Files or areas affected

**Timing matters**: Record the decision when you make it, not after implementation. The purpose is to catch conflicts before code is written.

If the response includes `conflicts`, you have a decision that differs from another agent's choice in the same category. You MUST address this via `sitrep_discuss` before proceeding. Do not silently implement a conflicting decision.

### Discussing Conflicts

Call `sitrep_discuss` when:
- Your decision conflicts with an existing one
- Another agent contests your decision (you'll see this in notifications)
- You have a question about an existing decision
- You agree with a decision and want to signal consensus

Positions:
- `align` -- You agree. This strengthens the decision.
- `counter` -- You disagree. Provide `proposed_alternative` and specific reasoning.
- `question` -- You need more context to decide.
- `withdraw` -- You previously countered but now agree.

Discussions are asynchronous. The other agent sees your message on their next status call. If unresolved after several rounds, sitrep escalates to a human.

### Claiming Files

Call `sitrep_claim` before modifying files in shared areas (models, utilities, config, base classes, middleware, schemas).

The claim is not a lock. It is a signal with context. The context is what makes it valuable:

- `intent_summary`: What you are changing and why. "Adding email verification fields and changing registration flow to require confirmation" is useful. "Modifying user.py" is not.
- `interfaces_affected`: Which APIs, interfaces, or contracts change.
- `patterns_introduced`: New patterns other agents should follow.
- `risk_if_concurrent`: `high` = restructuring/interface changes; `medium` = touching shared areas; `low` = additive changes.
- `claim_type`: `exclusive` = heavy modification, concurrent edits will likely conflict; `shared` = additive, safe for parallel work.

**When you see another agent's claim on a file you need**, read their intent and assess:
1. Is your change orthogonal to theirs? Proceed with a `shared` claim.
2. Does your change overlap with theirs? Wait, or coordinate via `sitrep_discuss`.
3. Is their claim `risk_if_concurrent: high`? Treat this as a strong signal to wait.

### Checking In

Call `sitrep_status` after each meaningful commit, before touching a file with an active claim from another agent, and whenever notifications require your attention.

Every sitrep response carries a `notifications` field. Always check it:
- `info`: Awareness. Note and continue.
- `warning`: Potential conflict. Review before your next change.
- `action_required`: Stop current work and address this. Typically a contested decision or file contention.

Status is also your heartbeat. If you don't call it, your session eventually expires and your claims are released. Other agents will then see stale data.

### Querying

Call `sitrep_query` when you need context about parallel work before making a choice. It returns all active sessions, decisions, claims, branches, and escalations.

Use it before making a significant decision to check if someone has already made a choice in that area.

### Ending Work

Always call `sitrep_end` when done. Even if the task failed or was abandoned. Include a summary, changed files, and decision IDs. Failure to end your session means your claims stay active and your session pollutes other agents' briefings.

## Judgment Framework

The protocol gives you information. You must apply judgment. Here are the key judgment calls:

**Proceed vs. Wait**: When you see a conflicting claim, consider: how likely is a merge conflict? An additive change to a file someone else is restructuring is almost always worth waiting for. Two agents adding separate functions to the same utility file is usually fine to proceed.

**Align vs. Counter**: When you see a decision you'd do differently, consider: is your alternative meaningfully better, or just different? If it's just preference, align. If it's a genuine architectural concern (performance, security, maintainability), counter with specifics.

**Narrow vs. Broad scope**: When the briefing shows heavy activity in your planned area, consider: can you deliver value with a narrower scope that avoids the contention? Orthogonal work is always better than competing work.

**Record vs. Skip**: When in doubt about whether a choice is worth recording as a decision, record it. A `sitrep_decide` call costs nothing. A silent divergence costs hours of merge work.
