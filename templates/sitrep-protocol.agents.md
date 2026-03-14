# Sitrep Coordination Protocol

This project uses Sitrep to coordinate parallel development across multiple agents and humans. You MUST follow this protocol for every task. Sitrep prevents silent architectural divergence by making in-flight decisions, file modifications, and parallel work streams visible across all agents in real time.

## Communication Model

You interact with sitrep by making MCP tool calls. Every response from sitrep carries your pending `notifications` -- messages from other agents' activity that you need to be aware of. There is no push mechanism; you receive updates only when you make a call. This means regular `sitrep_status` calls are essential for staying current.

## Bootstrap: Before Your First Sitrep Call

Before calling any sitrep tool, gather context from the local repo:

1. **Read `.sitrep/config.yaml`** from the repo root. It contains the `project_id` and default settings for this repository. If the file does not exist, use `"default"` as the project_id.
2. **Run `git config user.name`** to get a human-readable agent identifier. Use this as `agent_id`, or append a disambiguator if multiple agents share the same git user (e.g., `"ion-agent-1"`).
3. **Run `git remote get-url origin`** to get the `repo_url`. Pass this to `sitrep_begin` -- the server uses it to auto-resolve the project if `project_id` is missing.
4. **Run `git branch --show-current`** for the `branch` parameter.

Do this once per task, then pass all values into `sitrep_begin`.

## Required Workflow

### 1. Begin -- Before Any Work

```
sitrep_begin(
  task="<what you are about to do>",
  scope=["<files/dirs you will modify>"],
  branch="<git branch>",
  branch_intent="<feature|spike|experiment|analysis|hotfix>",
  repo_url="<from git remote get-url origin>",
  agent_id="<from git config user.name, or a consistent name>",
  project_id="<from .sitrep/config.yaml>"
)
```

**You MUST read the response and adapt your plan based on:**
- `active_sessions` -- If other agents' scope overlaps with yours, narrow your scope or plan around their work.
- `active_claims` -- If files you need are claimed with `risk_if_concurrent: high`, avoid those files until the claim clears.
- `recent_decisions` -- Existing architectural decisions are commitments. Align with them or formally challenge via `sitrep_discuss`.
- `warnings` -- Overlap alerts. Do not ignore them.

### 2. Decide -- When Making Architectural Choices

```
sitrep_decide(
  session_id="<your session id>",
  category="<decision domain, e.g. orm, auth, api-design>",
  decision="<what you chose>",
  rationale="<why>",
  affects=["<files or areas affected>"]
)
```

**When to call**: Whenever you make a choice that, if made differently by another agent, would create merge pain. Library choices, data model shapes, API design, error handling patterns, naming conventions, directory structure.

**When NOT to call**: Implementation details internal to a single function. Formatting. Anything that doesn't affect other files or agents.

**Timing**: Record when you decide, not after you implement. Early recording catches conflicts before code exists.

**If the response includes `conflicts`**: You MUST address them via `sitrep_discuss` before implementing. Do not silently proceed with a conflicting decision.

### 3. Discuss -- When Decisions Conflict

```
sitrep_discuss(
  session_id="<your session id>",
  decision_id="<decision to discuss>",
  position="<align|counter|question|withdraw>",
  message="<your reasoning>",
  proposed_alternative="<if countering, your alternative>"
)
```

- `align` -- You agree. Signals consensus.
- `counter` -- You disagree. MUST include `proposed_alternative` and specific reasoning.
- `question` -- You need more context.
- `withdraw` -- You previously countered but now agree.

Judgment: if your alternative is just preference, align. If it's a genuine architectural concern, counter with specifics. Discussions are async; unresolved conflicts escalate to humans.

### 4. Claim -- Before Modifying Shared Files

```
sitrep_claim(
  session_id="<your session id>",
  files=["<file paths>"],
  claim_type="<exclusive|shared>",
  intent_summary="<what you are changing and why -- be specific>",
  interfaces_affected=["<which APIs/contracts change>"],
  patterns_introduced=["<new patterns>"],
  risk_if_concurrent="<high|medium|low>"
)
```

**The context is the value.** A claim without a specific `intent_summary` is useless to other agents. "Modifying user.py" tells them nothing. "Adding email verification fields and changing the registration flow" lets them make a real decision about whether to proceed or wait.

**`claim_type`**: `exclusive` = restructuring or interface changes, concurrent edits will likely conflict. `shared` = additive changes, safe for parallel work.

**`risk_if_concurrent`**: `high` = you are changing structure or interfaces. `medium` = touching shared areas. `low` = purely additive.

**When you see another agent's claim on a file you need:**
1. Read their `intent_summary` and `interfaces_affected`
2. Orthogonal changes (different areas of the file): proceed with `shared` claim
3. Overlapping changes (same interfaces, same model fields): wait or coordinate
4. `risk_if_concurrent: high`: strong signal to wait

### 5. Status -- Your Heartbeat

```
sitrep_status(
  session_id="<your session id>",
  progress="<what you've done since last update>",
  files_changed=["<modified files>"]
)
```

**Call after every meaningful commit.** Also call before touching a file with another agent's active claim.

**Always check `notifications` in the response:**
- `info` -- Note and continue
- `warning` -- Review before your next change
- `action_required` -- **Stop and address before continuing work**

### 6. Query -- Getting Context

```
sitrep_query(
  question="<what you want to know>",
  scope="<optional file/area>",
  session_id="<your session id>"
)
```

Use before making a significant decision to check if someone else has already addressed the same area. Returns all active sessions, decisions, claims, branches, and escalations.

### 7. End -- Always Close Your Session

```
sitrep_end(
  session_id="<your session id>",
  summary="<what you accomplished>",
  files_changed=["<all files modified>"],
  decisions_made=["<decision ids>"]
)
```

**Always call this.** Even if the task failed, was interrupted, or abandoned. Unclosed sessions leave stale claims and pollute other agents' briefings.

## Branch Intent and Its Impact

The `branch_intent` you declare affects how sitrep treats your work:

| Intent | Meaning | Coordination Behavior |
|--------|---------|----------------------|
| `feature` | Production feature work | Full coordination: decisions, claims, divergence alerts |
| `hotfix` | Urgent production fix | Full coordination with elevated priority |
| `spike` | Technical exploration | Reduced coordination: decisions are informational, not commitments |
| `experiment` | Trying alternative approaches | Minimal coordination: other agents are not expected to align |
| `analysis` | Read-only investigation | No coordination impact: claims and decisions are informational only |

This matters. If you are spiking, your decisions should not block other agents. If you are building a feature, your decisions are commitments others should align with.

## Reasoning Principles

1. **The briefing shapes your plan.** The `sitrep_begin` response should change what you do, not just be acknowledged.
2. **Decide before implementing.** Record architectural choices before writing code. Catch conflicts before they become merge problems.
3. **Rich context on claims saves everyone time.** Be specific about intent, interfaces, and risk.
4. **Conflicts are conversations.** Engage constructively. The goal is the best decision for the codebase.
5. **When in doubt, query.** A `sitrep_query` costs nothing. Silent divergence costs hours.
6. **One concern per session.** Narrow scope reduces conflicts.
7. **Commit messages carry intent.** Explain the architectural why, not just the what.
8. **Notifications are not optional.** `action_required` means stop and respond. Ignoring it compounds the problem.
