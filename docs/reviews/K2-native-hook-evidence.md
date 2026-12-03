# K2: native Kiro PreToolUse hook evidence (index, 2026-12-03)

Raw payload files stay local (`logs/hook-payloads/` and `%TEMP%\revive-hook-payloads\`). They are not
published because they contain the Windows user path and full tool inputs. This index lists only names, sessions and
decisions. Inspected in the Kiro IDE agent session `sess_f7cb6dec-6600-4888-a8d8-a98a678f640e`.

## How a genuine payload is recognised

A payload written by the Kiro IDE has a `raw_stdin` object with `session_id`, `hook_event_name: "PreToolUse"`,
`cwd`, `tool_name` and `tool_input`. Test runs of `scripts/guard_scope.py` send hand-made JSON without
`session_id` or `hook_event_name`.

## `logs/hook-payloads/` (48 files, written before capture was moved out of the repository)

| Group | Files | Source | Decisions |
|---|---|---|---|
| Genuine, session `sess_756ad0bb-…` | 11 files `20261202T143751…` to `20261202T144147…` | Kiro IDE PreToolUse | 1 block (exit 2): `execute_pwsh` read-only `ls …golden` with `2>&1`, a **false positive** since fixed. 10 allowed (`execute_pwsh`, `str_replace` on `ui/seance.html`) |
| Genuine, session `sess_756ad0bb-…` | 12 files `20261203T015632…` to `20261203T020044…` and `20261203T022745…` to `20261203T022754…` | Kiro IDE PreToolUse | all allowed (`str_replace`, `fs_write` on ordinary files) |
| **Synthetic test fixtures** | 25 files `20261203T022543705599Z` to `20261203T022547434255Z` | pytest runs of the guard before capture became opt-in | no `session_id` or `hook_event_name`; **not Kiro evidence** |

## `%TEMP%\revive-hook-payloads\` (capture is now opt-in: `--capture` in both registered hooks)

Session `sess_f7cb6dec-…` (Kiro IDE client, model selection "Auto"):

| File | tool_name | Decision |
|---|---|---|
| `payload-20261203T050347050946Z.json` | `fs_write` to a file **outside the repository** (`%TEMP%\rv_skips.py`) | **exit 2, blocked**: "is protected or outside the repository". The IDE did not run the tool and returned the block to the agent as a hook instruction |
| later, same session (file not opened) | `execute_pwsh` reading `evidence/` with a `>` redirect to `%TEMP%` | **exit 2, blocked**: "command may rewrite existing evidence", as reported by the IDE to the agent. Conservative: the command only read evidence; the redirect target was outside the repository |
| 7 earlier files opened, `20261203T045310…` to `20261203T050553…` | `execute_pwsh`, `str_replace` | allowed |

The folder held 71 files when inspected; files from other sessions in it were not classified here.

`docs/reviews/K2-payload-sample.json` is the first row's `raw_stdin` with one change: the Windows user name is replaced by
`<user>` in the three path strings. It is therefore **not byte-identical** to the capture. Keys, order, tool name, session id
and all other text are as captured. `docs/reviews/K2-native-block-record.json` transcribes the same capture's decision fields
(exit code, decision text). Both are published on the replay site only as redacted copies; the manifest marks them.
`tests/acceptance/test_s3_court_and_guard.py` replaces every path-like string in the sample before use, so the redaction
does not change what those tests check.

## What this proves and what it does not

* **Proven:** the Kiro IDE fires the registered PreToolUse guard on `fs_write`, `str_replace` and `execute_pwsh`, passes
  the payload shape above, and honours exit code 2 by not running the tool.
* **Not yet shown natively:** a block of a write to a **protected file inside the repository** (for example
  `golden/output_basic.txt`). The script blocks it in tests (`tests/test_guard.py`, `tests/test_guard_fixture.py`), but no
  IDE attempt has been recorded. A safe procedure is in `docs/FINAL-READINESS-2026-12-03.md` (disposable copy only).
