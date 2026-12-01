# Consolidated execution prompt for Kiro's native agent — NOT YET EXECUTED

Prepared 2026-12-01 by Claude Code. To be pasted by the owner into a Kiro Crew chat whose agent is
Kiro (KAS backend) and whose session is rooted at the `revive` folder, **only after** credits are
confirmed and `docs/KIRO-HOOK-PLAN.md` steps 1–3 pass. Send one task at a time; wait for Claude's
review before the next.

---

You are implementing REVIVE's Migration Court. Read first: `.kiro/steering/*.md`,
`.kiro/specs/migration-court/requirements.md`, `design.md`, `tasks.md`, and
`.kiro/specs/copilot-court-repair/requirements.md` + `design.md` (referenced as CCR).

Rules you must follow:
1. Implement exactly one task from `.kiro/specs/migration-court/tasks.md`, in order, starting with
   **{TASK_ID}**. Do not start the next task.
2. Never modify the protected files listed in requirements.md INV-1. If a task seems to need it,
   stop and say why.
3. No new runtime dependencies; Python stdlib only for new modules. No network, no model/API keys.
4. Every number you write in docs or UI must come from a run you executed in this session or an
   existing evidence file you name. Do not invent results. If a test fails, report the output.
5. Keep all existing tests passing (`python -m pytest -q`). Run at most one heavy process at a time.
6. Commit only this task's files with message
   `<TASK_ID>: <summary>` and trailers
   `Implemented-by: Kiro native agent (Kiro Crew session <id>)` and `Reviewed-by: pending (Claude Code)`.
   Do not push.
7. Do not describe earlier work in this repository as yours; it was written by Claude Code.
8. Finish with: files changed, commands run with their exact outputs, open issues.

For task A0 specifically: create hooks only with your `createHook` tool; first create a
logging-only PreToolUse hook to capture one real payload, then write `scripts/guard_scope.py`
against that format, then create `revive-guard` (PreToolUse, block with exit code 2) and
`revive-verify` (fileEdited, matcher
`(^|[\\/])(server\.py|engine[\\/].+\.py|pairs[\\/].+\.py|scripts[\\/].+\.py)$`, command
`python scripts/hook_verify.py --trigger kiro-hook`, timeout 300). Then attempt one edit inside
`golden/` (expect it to be blocked) and one comment added-then-removed in `server.py`.
