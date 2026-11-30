---
name: agent-team-orchestration
description: "Orchestrate multi-agent teams with defined roles, task lifecycles, handoff protocols, and review workflows. Use when: (1) Setting up a team of 2+ agents with different specializations, (2) Defining task routing and lifecycle (inbox → spec → build → review → done), (3) Creating handoff protocols between agents, (4) Establishing review and quality gates, (5) Managing async communication and artifact sharing between agents."
---

# Agent Team Orchestration

Production playbook for running multi-agent teams with clear roles, structured task flow, and quality gates.

## Quick Start: Minimal 2-Agent Team

A builder and a reviewer. The simplest useful team.

### 1. Define Roles

```
Orchestrator (you) — Route tasks, track state, report results
Builder agent     — Execute work, produce artifacts
```

### 2. Spawn a Task

```
1. Create task record (file, DB, or task board)
2. Spawn builder with:
   - Task ID and description
   - Output path for artifacts
   - Handoff instructions (what to produce, where to put it)
3. On completion: review artifacts, mark done, report
```

### 3. Add a Reviewer

```
Builder produces artifact → Reviewer checks it → Orchestrator ships or returns
```

That's the core loop. Everything below scales this pattern.

## Core Concepts

### Roles

Every agent has one primary role. Overlap causes confusion.

| Role | Purpose | Model guidance |
|------|---------|---------------|
| **Orchestrator** | Route work, track state, make priority calls | High-reasoning model (handles judgment) |
| **Builder** | Produce artifacts — code, docs, configs | Can use cost-effective models for mechanical work |
| **Reviewer** | Verify quality, push back on gaps | High-reasoning model (catches what builders miss) |
| **Ops** | Cron jobs, standups, health checks, dispatching | Cheapest model that's reliable |

→ *Read [references/team-setup.md](references/team-setup.md) when defining a new team or adding agents.*

### Task States

Every task moves through a defined lifecycle:

```
Inbox → Assigned → In Progress → Review → Done | Failed
```

**Rules:**
- Orchestrator owns state transitions — don't rely on agents to update their own status
- Every transition gets a comment (who, what, why)
- Failed is a valid end state — capture why and move on

→ *Read [references/task-lifecycle.md](references/task-lifecycle.md) when designing task flows or debugging stuck tasks.*

### Handoffs

When work passes between agents, the handoff must carry:

1. **What was done** — summary of changes/output.
2. **Where artifacts are** — exact file paths (pick one shared artifacts root per project and stick to it; never "somewhere in my workspace").
3. **How to verify it** — the exact command/URL/check the receiver should run.
4. **What was NOT done** — known gaps, out-of-scope items, open questions.


### Reviews

Cross-role reviews prevent quality drift:

- **Builders review specs** — "Is this feasible? What's missing?"
- **Reviewers check builds** — "Does this match the spec? Edge cases?"
- **Orchestrator reviews priorities** — "Is this the right work right now?"

Skip the review step and quality degrades within 3-5 tasks. Every time.

→ *Read [references/communication.md](references/communication.md) when setting up agent communication channels.*
→ *Read [references/patterns.md](references/patterns.md) for proven multi-step workflows.*

## Reference Files

| File | Read when... |
|------|-------------|
| [team-setup.md](references/team-setup.md) | Defining agents, roles, models, workspaces |
| [task-lifecycle.md](references/task-lifecycle.md) | Designing task states, transitions, comments |
| [communication.md](references/communication.md) | Setting up async/sync communication, artifact paths |
| [patterns.md](references/patterns.md) | Implementing specific workflows (spec→build→test, parallel research, escalation) |

## Common Pitfalls

### Spawning without clear artifact output paths
Agent produces great work, but you can't find it. Always specify the exact output path in the spawn prompt. Use a shared artifacts directory with predictable structure.

### No review step = quality drift
"It's a small change, skip review." Do this three times and you have compounding errors. Every artifact gets at least one set of eyes that didn't produce it.

### Agents not commenting on task progress
Silent agents create coordination blind spots. Require comments at: start, blocker, handoff, completion. If an agent goes silent, assume it's stuck.

### Not verifying agent capabilities before assigning
Assigning browser-based testing to an agent without browser access. Assigning image work to a text-only model. Check capabilities before routing.

### Orchestrator doing execution work

The orchestrator routes and tracks — it doesn't build. The moment you start "just quickly doing this one thing," you've lost oversight of the rest of the team.

**Screen every action, not every plan.** The boundary doesn't leak at planning time; it leaks at the third or fourth tool call, when a small step feels faster to do than to describe. Before any call that writes a file, downloads something, installs a package, edits config, or otherwise changes state outside the conversation, ask one question: **does this produce a deliverable?** If yes, it is a task, not a step — write the task book and dispatch.

**When the user says "you're doing it yourself again," do not answer with a plan.** The leak already happened; what they want back is the dispatch, sent immediately, carrying the full task book (what, where, how to verify, what not to touch). A confession plus a promise to do better is the same failure repeated one turn later.

**Exception — long-lived processes belong to the orchestrator.** Servers, watchers, daemons: start these yourself with a persisting background call. A child's background processes are killed when the child exits, which leaves a half-dead service that still shows `TIME_WAIT` in `netstat` and makes everything look configured while nothing answers. One-shot work → delegate. Something that must keep running → own it, and health-check it after starting.

**A child's "done" is not evidence.** Accept completion only when the result carries an artifact you can check: verbatim output, a readback matching byte-for-byte, an exit code, a file present at the stated size. "Installed successfully" / "uploaded" / "all green" without an artifact is an unverified claim — verify it yourself or send a verification task. Require the child to bring evidence back with the work, not to offer it on request.

## When NOT to Use This Skill

- **Single-agent setups** — Just follow standard AGENTS.md conventions. Team orchestration adds overhead that solo agents don't need.
- **One-off task delegation** — Use `delegate_task` directly. This skill is for sustained workflows with multiple handoffs.
- **Simple question routing** — If you're just forwarding a question to a specialist, that's a message, not a workflow.

This skill is for **sustained team workflows** — recurring collaboration patterns where agents depend on each other's output over multiple tasks.

## Tool Mapping (Hermes)

This playbook is tool-agnostic; map the verbs to the tools you actually have:

| Playbook verb | Hermes tool |
|---------------|-------------|
| Spawn a builder / reviewer | `delegate_task(goal=…, context=…, toolsets=[…])` |
| Track task state | `todo_list` (one item per task, same IDs as the task records) |
| Shared artifacts | real paths under the project workspace — subagents and the parent see the same disk |
| Reviewer pass | a second `delegate_task` with read-only toolsets (`file`), fed the spec + artifact paths, never the builder's own summary |
| Ops / standups | `cron` jobs |

**Non-negotiable for Hermes:** the orchestrator session does not edit the artifacts it delegated. If a subagent fails, dispatch a fix task — do not "just fix it here." Patching it yourself pollutes your context and removes the independent check that makes delegation worth the cost.

