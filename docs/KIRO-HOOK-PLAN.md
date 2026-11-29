# Plan — genuine Kiro agent work and hook execution in REVIVE

Prepared 2026-11-29 by Claude Code from a read-only inspection of Kiro Crew 0.12.2 and its KAS
0.66.33 engine. **Nothing here has been executed with the Kiro agent yet** (the Kiro account hit its
monthly usage limit; hackathon credits applied for). Steps marked *verify* are inferred from the
installed code and must be confirmed live.

## What was found

| Fact | Source |
|---|---|
| Kiro Crew runs Kiro's own engine: `agent.acp_backend = kas`, `agent.kas_bundle = true`; KAS 0.66.33 + Node 22.23.3 in `~/.kiro/crew/engines/kas/0.66.33` | `kirocrew doctor` |
| KAS loads hooks from `<workspace root>/.kiro/hooks/*.json` (and a global `~/.kiro/hooks`) and watches that folder for changes | KAS bundle `acp-server.js` (constants `.kiro`, `hooks`, `.json`; hook file watcher) |
| KAS hook file format: `{"version":"v1","hooks":[{"name","trigger","description?","matcher?","action":{"type":"command","command","timeout?"} \| {"type":"agent","prompt"}}]}` | KAS `createHook` tool writer |
| Triggers include `PostFileSave` (alias `fileEdited`), `PostFileCreate`, `PreToolUse`, `PostToolUse`, `SessionStart`, `Stop`, `PostTaskExec`; for file triggers `matcher` is a **regular expression on the file path** | KAS trigger map and matcher builder |
| REVIVE's existing hook `.kiro/hooks/revive-verify.kiro.hook` is the **Kiro IDE** format (`when`/`then`, `.kiro.hook` extension) — KAS does **not** load it | file extension filter `.json` |
| Kiro Crew's default workspace root is `C:\Users\kavit\.kiro\crew\workspace` (the parent of `revive`), so a default session would read hooks/steering from the parent, not from REVIVE | `session_map.json` cwd; config `default_workspace` |
| Kiro Crew workspace entries may point at an absolute directory | `kiro_crew/config/loader_locations.py: workspace_dir_from_entry` |
| The old disabled `.kiro/hooks/auto-verify.json` would have been in KAS's load path, and its command rewrites `cobol/input.dat`; moved to `.kiro/hooks-archive/auto-verify.json.disabled` | this change |

## Steps once credits are confirmed (owner actions in **bold**)

1. **Kiro Crew app → Settings → About → Restart gateway** (so the app's gateway uses KAS).
2. Root a Kiro session at REVIVE. Preferred (*verify*): in the Kiro Crew dashboard start a new chat
   and pick the folder `revive`. Fallback, with owner approval, a workspace entry:
   `kirocrew config set workspaces.revive.dir "C:\Users\kavit\.kiro\crew\workspace\revive"` and an
   agent that uses workspace `revive` (exact agent-entry command to be confirmed with
   `kirocrew config get agents` before use).
3. Read-only check prompt to Kiro: print the working directory, list `.kiro/specs`,
   `.kiro/steering`, `.kiro/hooks`, quote the first heading of `.kiro/steering/project.md`, state
   agent and model. Claude then checks Kiro Crew's usage log for a KAS row with credits > 0.
4. Ask **Kiro** to create the hook with its own `createHook` tool (so the hook's provenance is
   Kiro's): name `revive-verify`, trigger `fileEdited`, matcher
   `(^|[\\/])(server\.py|engine[\\/].+\.py|pairs[\\/].+\.py|scripts[\\/].+\.py)$`, action
   command `python scripts/hook_verify.py --trigger kiro-hook`, timeout 300. Expected file:
   `.kiro/hooks/revive-verify.json`. (The protected `python/invoice.py` is deliberately not a
   trigger: nobody edits it.)
5. Ask Kiro to add, then remove, a one-line comment at the end of `server.py` (not in any
   challenge fingerprint, so recorded results stay valid).
6. Claude verifies independently: a new `evidence/hook-runs/hook-*-kiro-hook.json` whose time is
   after the edit; `kirocrew logs` shows the hook event; `git diff` shows only the hook file and the
   net-zero `server.py` change; protected hashes unchanged. Only then is "hook fired in Kiro"
   written in `docs/KIRO_USAGE.md`, with the evidence file name.

## Known unknowns (to confirm in step 3–6)

* How KAS passes the edited file to a command hook (JSON on stdin is likely; `hook_verify.py` does
  not need it — `--file` is optional).
* Whether a dashboard chat can be rooted at a sub-folder without a workspace entry.
* Whether `kirocrew chat -m` (CLI) and dashboard chats share the same workspace root.

## Rules for the work that follows

* Kiro's native agent implements `.kiro/specs/copilot-court-repair/` task by task; Claude Code
  reviews and re-verifies each task and writes `docs/reviews/<task>.md`.
* Commits say who implemented and who reviewed. Earlier Claude Code work is never re-labelled as
  Kiro work. Only the 2026-11-09 KAS turns (16 turns, 50.19 credits) and work done after credits
  arrive count as Kiro usage.
