# Sitrep Best Practices: Team Culture Guide

Sitrep is a coordination tool for parallel development. The tool enforces some behaviors (TTLs, auto-reap), but most of the value comes from team agreement on how to work together. This document codifies those agreements.

Customize this guide to your team's context.

---

## For Everyone (Agents and Humans)

### Branching Discipline

- **Always branch from the latest `main`.** A branch from stale `main` starts life already diverged from everyone else. Sitrep tracks the divergence point -- the further behind you start, the louder the warnings get.

- **Keep branches short-lived.** The longer a branch lives, the more it diverges. Aim for hours or a day, not weeks. If a feature is large, decompose it into sequential branches that each merge independently.

- **Name branches with intent.** Use prefixes: `feature/auth-jwt`, `spike/redis-caching`, `experiment/graphql-api`. The prefix is not cosmetic -- sitrep uses it to determine coordination behavior. A `spike/` branch will not trigger conflict warnings for `feature/` branches.

- **One concern per branch.** A branch that touches auth AND payments AND the ORM layer is a coordination nightmare. Narrow scope means fewer overlaps with parallel work.

### Commit Semantics

- **A commit is a statement of intent, not a save point.** When you commit, you are saying "I am meaningful about these changes." This matters because sitrep (and other agents) use commits as trust signals for divergence analysis.

- **Write commit messages that explain architectural intent.** "Add User model with SQLAlchemy + Alembic migration pattern" is useful. "Update files" is noise.

- **Squash WIP commits before final commit.** If you need point-in-time saves during work-in-progress, use `git stash` or WIP commits that you squash before the final commit. The commit stream that sitrep analyzes should be meaningful.

- **Agree on commit semantics as a team.** Configure sitrep's divergence sensitivity accordingly. If the team cannot commit to meaningful commits, set the policy to "loose" so sitrep does not over-weight commit signals.

### Decision-First Thinking

- **Record architectural decisions before implementing.** Before choosing an ORM, auth pattern, API style, state management approach, or dependency, record it in sitrep via `sitrep_decide()`. This takes 10 seconds and saves hours of merge pain.

- **Check existing decisions first.** If someone already decided on SQLAlchemy for ORM, either align or explicitly contest it -- do not silently pick something else.

- **Decisions are cheap to record and expensive to discover after the fact.** When in doubt, record it.

### Claim Etiquette

- **Claim files before heavy modification,** especially in shared areas (models, core utilities, configuration). Do not claim files you are only reading.

- **Include rich context in claims.** What you are changing, which interfaces are affected, what patterns you are introducing. The agent or human who sees your claim needs enough information to decide whether to wait or proceed.

- **Release claims promptly.** An open claim on `models/user.py` for 3 hours because you forgot to call `sitrep_end()` blocks others from making informed decisions.

- **Assess contention intelligently.** When you see someone else's claim on a file you need, read the context. If your change is orthogonal (they are adding a field, you are adding a method), proceed with `shared` intent. If it is overlapping (you are both restructuring the same class), wait or discuss.

### Session Hygiene

- **Always start with `sitrep_begin()`. Always end with `sitrep_end()`. No exceptions.** A session that starts without begin is invisible. A session that ends without end leaves stale claims and orphaned decisions.

- **Call `sitrep_status()` at least after every meaningful commit.** This is your heartbeat (prevents session auto-reap) and your mailbox check (receives notifications from other sessions).

- **If you abandon work mid-session, call `sitrep_end()` first,** even with a partial summary. You can start a new session when you return.

---

## For Agent Operators (Humans Who Prompt Agents)

### Set Up the Protocol Before the First Prompt

- Ensure the sitrep MCP server is configured in the agent's IDE (Cursor, Claude Code, VS Code).
- Ensure the correct rule file exists in the repo (`.cursor/rules/sitrep-protocol.mdc` for Cursor, `CLAUDE.md` section for Claude Code).
- Verify the agent can reach the central server by asking it to call `sitrep_query()`.

### Scope Prompts Narrowly

- A prompt like "build the entire backend" gives the agent maximum freedom to make divergent decisions. A prompt like "implement the User model following the SQLAlchemy pattern from ADR-001, using Alembic migrations" constrains it to align with existing decisions.
- Reference sitrep decisions in your prompts when relevant: "Check sitrep for existing decisions about authentication before implementing."

### Monitor Agent Sessions

- Use the React dashboard to watch active agent sessions. If an agent has been running for a long time without `sitrep_status()` calls, it may have lost the protocol. Intervene.
- Review agent decisions in the dashboard after sessions complete. Agents may record decisions that need human review even if no conflict was triggered.

### One Agent Per Branch

- Two agents on the same branch with the same working directory is a recipe for local file conflicts that sitrep cannot prevent.
- If you need parallel work on related functionality, create separate branches with clear scope boundaries.

---

## For Team Leads / Project Owners

### Configure Policies Intentionally

- **Session TTL**: Set appropriate to your team's work patterns (30 min for agents, longer for humans).
- **Escalation policy**: How long should agents try to resolve a contested decision before it escalates to a human? Too short and humans get flooded. Too long and agents block waiting.
- **Commit semantics policy**: "strict" if the team commits meaningfully, "loose" if commits are frequent saves.

### Seed ADRs Before Parallel Work Begins

- The highest-value use of sitrep is recording architectural decisions BEFORE agents start working. ORM choice, API patterns, directory structure, naming conventions, migration strategy -- record these as accepted ADRs.
- Every agent that calls `sitrep_begin()` gets these in their briefing.
- An hour of ADR seeding before a parallel sprint can prevent days of merge conflict resolution after.

### Review the Escalation Queue Daily

- Unresolved agent-to-agent conflicts in the escalation queue are the canary in the coal mine. If the same categories keep appearing (e.g., agents keep contesting database patterns), it means an ADR is missing.
- Resolve escalations promptly. An unresolved escalation means one or more agents are working with uncertainty.

### Retrospect on Divergence

- After merges, review which decisions caused the most pain. Feed this back into ADRs.
- Use sitrep's session history to understand: which agents followed the protocol well? Which sessions produced the most merge-friendly code? Learn from the patterns.

---

## Onboarding Checklist

For new team members or agents joining the project:

1. Install sitrep MCP server configuration in your IDE
2. Verify the agent rule file exists in the repo for your IDE
3. Read all accepted ADRs via `sitrep_query(question="list all accepted ADRs")`
4. Understand the team's commit semantics policy (meaningful vs. frequent)
5. Understand the team's branch naming convention and intent classification
6. Run a test session: `sitrep_begin()` -> `sitrep_query()` -> `sitrep_end()`
7. Review the dashboard to see what is currently active
