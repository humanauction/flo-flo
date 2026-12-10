# Session handover and persistence protocol

## Purpose

This protocol preserves implementation context, architectural decisions, debugging history, and roadmap progress across human and agent sessions.

Git history explains what changed.

The handover record explains why.

---

## At session start

1. Read:
    - AGENTS.md
    - docs/session-handover.md
    - docs/development-roadmap.md
    - current README

2. Review:

```code
git status --short
git log --oneline -10
```

Identify:
current milestone
unfinished work
failing tests
active branch
Reproduce the smallest relevant test before making changes.
During a session
Keep changes focused.
Update roadmap progress when implementation status materially changes.
Record architectural decisions in committed documentation.
Prefer deterministic tests over live-service tests.
Isolate OpenAI-dependent behaviour whenever possible.
Preserve provenance and audit visibility.
Required handover record

Create or update:

docs/handover/current.md

for sessions that:

modify code
modify schema
change RAG behaviour
alter generation workflows
change testing strategy
add/remove dependencies

Use this template

```template
Current handover

Updated: YYYY-MM-DD HH:MM TZ

Owner/session: Name

Objective: One sentence

Completed
Change made
Why it was made
Tests/docs updated
Verification

Commands executed:

...

Results:

...

```

## Architectural decisions

Decision
Rationale
Future implications

## Known risks and blockers

Outstanding work
Safe workaround

## Next smallest safe step

One actionable task
Acceptance criterion

## Definition of done

A task is not complete until:

- implementation works
- tests pass
- documentation reflects reality
- roadmap reflects reality
- handover is updated

Failed tests must be documented rather than ignored.
