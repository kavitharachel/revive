# REVIVE — Winner-Readiness Assessment

Kiroween 2026 · Resurrection category · assessed 2026-11-22 against commit `2fbb263`

This is an assessment, not a prediction. It gives no scores and does not promise a win. Every claim below was
re-checked on 2026-11-22 unless it is marked **UNVERIFIED**.

---

## 1. Verdict

**Strengthen. Do not abandon and do not fully redesign.** The verification engine is real, it reproduces,
and one part of it is unusual among the competitors I inspected. Three weaknesses could cost the entry more
than any feature can win back:

1. **Kiro usage is thin and partly undocumented.** This is a possible eligibility risk.
2. **The "legacy" COBOL was written for this hackathon**, so the "COBOL defects" are defects in code the
   project wrote itself.
3. **A judge cannot run it.** It needs Windows and GnuCOBOL, there is no hosted URL, and a fresh clone shows
   a stale score.

Fix those first. Then add one feature that no inspected competitor has: **causal proof of each
discrepancy (counterfactual replay).**

---

## 2. What was verified (2026-11-22)

All runs used a fresh `git clone` of `2fbb263` in a scratch folder, so the working tree was never touched.
Machine: Windows 11, Python 3.11.9, GnuCOBOL 3.2.0.

| Claim | Result | Notes |
|---|---|---|
| Repo + commit `2fbb263` | **Confirmed** | Single commit, clean tree, branch `main`, no remote |
| 164 passing tests | **Confirmed**: 164 passed, 0 failed, 0 skipped, protected files unchanged | `scripts/verify_all.py`, 43 s |
| 14 end-to-end checks | **Confirmed 14/14**, with a caveat | Crashes with `UnicodeEncodeError` on a default Windows console (cp1252). Passes only with `PYTHONIOENCODING=utf-8`. A judge running it will hit this |
| 2,000 fuzzing runs | **Confirmed, identical numbers** | Valid 909/1000 MATCH (91 = D5, 0 FINANCIAL). Adversarial 547/1000 MATCH; STRUCTURE 42, FINANCIAL 164, PY_REJECT 109, COBOL_FAIL 138, PY_CRASH 0. Both balanced, 0 unexplained |
| `invoice.exe` comes from `invoice.cob` | **Confirmed** | Recompiled the source; all 4 golden outputs match byte-for-byte (SHA-256) |
| Signature demo (M8 `>=`) | **Confirmed** | Passes 4/4 golden tests, caught on seeded case 0, shrunk 6→2 records in 12 oracle runs, fix re-verified |
| D4 (COBOL bills 100,000,010.00 as 10.00) | **Confirmed live** | `fuzz/replay.py evidence/counterexamples/manual-d4-line-total-wraps.dat` |
| Mutation score 100% / 89.5% | Evidence file confirmed, **but the UI shows 82.4%** on a fresh clone | See defect B1 |
| GUI renders | **Confirmed** (one screenshot, first time anyone has checked) | Header badge shows "MUTATION SCORE 82.4% (14/17)" |

### Defects found during verification (not fixed; no application code was changed)

- **B1: stale score on every fresh clone.** `server.py:395` picks the "latest" mutation file by modification
  time. Git checkout gives every file the same mtime, so the Phase-2 file (82.4%) wins over the Phase-A file
  (100%). Every judge who clones the repo sees the wrong number. Fix: select by a field inside the file
  (`tag`/timestamp) or a manifest, not by mtime.
- **B2: e2e script crashes on a default Windows console.** Fix: `sys.stdout.reconfigure(encoding='utf-8')`
  at the start of `scripts/e2e_check.py`, or ASCII-only output.
- **B3: "0 unexplained" is weaker than it sounds.** `fuzz/explain.py` marks a case as explained when the
  *input* contains a trigger for some D-rule. It does not show that the rule *caused* the observed delta. An
  unrelated port bug inside a case that also overflows (D5) would be counted as "explained". Improvement #1
  closes this gap.
- **B4: stale spec.** `.kiro/specs/design.md` still says NEAREST-EVEN rounding, a `PIC 9(6)V99` layout and no
  H/I record prefix. The steering file corrects this, but the spec does not. A judge reading `.kiro/` sees a
  design that contradicts the code.

---

## 3. Competitive comparison

I inspected the GitHub repositories directly (README, file tree, `.kiro/`, commit count, key source). I did
not run any of them. Their reported numbers are their own claims and remain **UNVERIFIED**.

| Project | Oracle | What it really is (from the repo) | Kiro evidence in the repo | Commits | Threat |
|---|---|---|---|---|---|
| **cobol-coroner** (yarahmouni) | Real GnuCOBOL vs Java ports | Regression auditor. Six banking "traps" (EBCDIC collation, COMP-3 sign, zoned overpunch, REDEFINES), field-level diff, **dollar exposure**, ALIVE/ZOMBIE/ERROR **verdict**, reproducible **certificate** with SHA-256 of every input, **live hosted demo**, audit of a path in AWS CardDemo (real-world code) | Very strong: 7+ specs, skills, custom agent, MCP, a Kiro "power", a 126-entry review log, KIRO_USAGE.md that cites evidence | 100+ | **Highest** |
| **necromancer-cobol** (AishaSimrah) | Real GnuCOBOL vs TypeScript | Property-based equivalence engine with shrinking; server still in progress (README says "starter kit") | Strong and authentic: `.config.kiro` and `tasks.meta.json` (Kiro IDE spec-mode artifacts), one commit per spec task | 87 | High on Kiro story, medium on product |
| **NecroCore** (whatever0148-cmd) | **Its own** interpreter vs its own WASM output | Rust COBOL-subset + CHIP-8 lifter to WebAssembly, CFG "ghost/vampire/zombie" analysis, 60,000/60,000 parity | 6 specs, 10 steering files, 9 hooks, 4 agents, MCP | 24 | Medium. Impressive breadth, but parity is self-referential |
| **necrobol-kiroween** (DaoHuuTrong2404) | **Its own** COBOL-85 VM vs its own transpiled Python | Parser/VM, EBCDIC/COMP-3/punch-card visualisers, EARS spec generator, MCP server, CRT web UI | Hooks, MCP, EARS specs | **1** (created 2026-11-21) | Medium on show, low on rigor: "100% proof" compares the tool with itself |
| **ghostwriter** | — | **No Kiroween repository found** (GitHub search: only unrelated projects) | — | — | Unknown |
| **lazarus** | — | **No Kiroween repository found.** `mrm413/lazarus-cobol-java` is a COBOL→Java project from March 2026, with no `.kiro/`. It is probably not an entry | — | — | Unknown |

**What this means for REVIVE:**

- **Not unique:** a real-GnuCOBOL oracle, differential fuzzing, shrinking, field-level diffs, money exposure
  and a hashed verdict. Coroner has all of these, plus a live site and real-world code. A forensic
  investigation with a verdict (item 6 of the brief) **would match Coroner, not beat it.**
- REVIVE is ahead of NecroCore and NecroBOL on rigor: they compare their own implementation with itself.
  Judges may not notice unless REVIVE says so plainly ("our oracle is the real 2026 GnuCOBOL binary, not a
  re-implementation").

---

## 4. What is genuinely distinctive about REVIVE

Ranked by how defensible each point is against the projects above:

1. **The oracle is allowed to be wrong.** All four competitors treat the reference as truth. Coroner
   explicitly never blames the port when COBOL fails. REVIVE keeps a register that classifies every
   difference as PORT, COBOL-DEFECT, BOTH, UNSUPPORTED or COSMETIC, and records a decision for each:
   *preserve legacy* (D1, D9), *refuse input* (D7, D8) or *deliberately do not copy the defect* (D2–D6).
   Real modernisation looks like this: you must not resurrect the bug that bills 100,000,010.00 as 10.00.
   This is REVIVE's thesis and should lead the pitch.
2. **It tests the tester.** A 21-mutant catalogue with written equivalence proofs (M16, M18) shows the golden
   tests miss M8 and M12, while the oracle catches them. Coroner has faulty ports per trap, which is close, but
   it has no score for the verifier itself.
3. **Complete accounting.** All 2,000 cases are balanced: match + explained = executed. PY_REJECT (intended
   refusal) is kept separate from PY_CRASH. It is honest bookkeeping, but see B3.
4. **Evidence honesty.** LIVE / REPLAY / SIMULATION labels, and a README "Limits" section. This is credible,
   though not a feature by itself.

**Not distinctive:** COBOL→Python conversion, differential testing and shrinking.

---

## 5. Top three improvements

### #1 Counterfactual replay: "Resurrect the bug to prove it" (highest priority)

For each COBOL-DEFECT rule (D2–D6), add a **legacy-emulation switch** in a *shadow* copy of the port that
reproduces only that COBOL behaviour (for D4, keep the low 8 integer digits). Then re-run every non-matching
case with that switch on.

- If the shadow now matches COBOL **byte-for-byte**, the rule is **proven** to be the cause, not just present
  in the input.
- If a case still differs with every relevant switch on, it is a **true unexplained difference**. This closes
  hole B3 and makes "0 unexplained" mean something.
- **Demo moment:** "Python is right and COBOL is wrong. Proof: we resurrect COBOL's bug inside Python, and the
  outputs become identical, to the byte." No inspected competitor does this.
- Production `python/invoice.py` stays clean. The switches live in a separate module that only the verifier
  loads (the mutation engine already loads patched source this way).
- Estimate: 2–3 days. Most of the plumbing (oracle, patch loading, register) already exists.

### #2 Forensic Case File with a three-way, replayable verdict

This is item 6 of the brief, built so it says something Coroner does not.

- Judge picks a case (D1–D9 plus the M8 flaw). Ghost and Resurrection appear side by side, with exact field
  deltas, the `invoice.cob` line and the Python line. *Most of this exists in `/api/trace`.*
- **Financial consequence panel:** show only amounts observed in that case (for example "COBOL under-bills
  100,000,000.00 on this invoice"). Any "per year" projection must be visibly labelled as a scenario with a
  stated assumption, never as a finding.
- **Evidence chain:** the input bytes, the minimised counterexample, the counterfactual result (#1), the
  register entry and the decision record.
- **Verdict:** a third outcome beyond pass/fail: `FAITHFUL`, `PORT DEFECT` or `INTENTIONAL DIVERGENCE (legacy
  defect not resurrected, approved in D-n)`. It is written as a JSON bundle with SHA-256 of the source, the
  binary, the port and the inputs, plus a `verify_verdict.py` that re-runs it.
- **Feasibility: yes,** about 3 days on top of #1. The server, trace API, counterexamples and register are
  already there. New work: the case-picker UI, the verdict bundle and the verifier script.

### #3 "Sneak a bug past the séance": a live judge challenge

Judges type a one-line change into the port in the UI (or pick from the M1–M21 catalogue). REVIVE runs golden
tests, then seeded fuzzing against the real binary, and shows whether golden tests alone would have shipped it
and how many seeded cases it took to catch.

- It is memorable because the judge is the one being outwitted. It also turns the mutation engine (#2 in §4)
  into something people can feel.
- Safety: local only (the server already refuses other origins). Accept a single-line diff to
  `invoice.py` only, with no imports or calls, and run it in a subprocess with a timeout. On a hosted demo,
  restrict it to the catalogue.
- Estimate: 1–2 days. **Cut this first if the schedule slips.**

---

## 6. Kiro usage: what is really demonstrated

| Feature | In the repo | Evidence it was used through Kiro |
|---|---|---|
| Steering (3 files) | Yes. `cobol-rules.md` has a dated "verified behaviour" section that corrects early AI assumptions, which is a good story | The local Kiro agent session on 2026-11-09 created them |
| Specs (requirements/design/tasks) | Yes, but one flat spec. Not EARS. No `.config.kiro` / `tasks.meta.json`. `design.md` is stale (B4) | Kiro session 2026-11-09 only |
| Hooks | `revive-verify.kiro.hook` (when/then). `auto-verify.json` is admitted to be an unofficial schema | **Never observed firing.** README and TEST-REPORT say so |
| MCP / agents / skills / powers | None | None |

**Local evidence outside the repo:** `~/.kiro/logs/20261109T103624461/kiro.log` and one 985-line agent
session (`~/.kiro/sessions/…/messages.jsonl`) from 2026-11-09 10:36–15:02 UTC. The log identifies a
`kiroAgent` with client `kiro-ide`, run through the **Kiro Crew** layer. That session planned the project and
built Phase 1. **No Kiro session exists for 2026-11-13 → 11-15**, when the port, fuzzing, mutations, server
and UI were built. `.kiro/steering/project.md` says the port was planned "via Claude Code + MCP".

**Assessment:** compared with Coroner and Necromancer, REVIVE's Kiro story is the weakest of the serious
entries. If the rules require the project to be built with Kiro, this is an **eligibility risk**, not just a
scoring risk. Whether "Kiro Crew" counts as Kiro is **UNVERIFIED**. Coroner's decision log notes it dropped
Kiro Crew from its plan, which suggests organisers or entrants treat it as distinct.

**Remedy (honest, not cosmetic):**

1. Build #1 and #2 **in the Kiro IDE using spec mode**, with one spec per feature, EARS requirements and task
   execution. Commit after each task, so the history shows it.
2. Install the Kiro IDE and **record the hook firing** on an `invoice.py` edit. Put it in the video.
3. Fix `design.md` through Kiro, as a spec update.
4. Write `docs/KIRO_USAGE.md` like Coroner's. Say plainly what Kiro built (Phase 1, the new features) and what
   another tool built. Do not claim MCP, agents or hook execution that did not happen.

---

## 7. Git metadata, privacy and eligibility

| Item | Finding | Risk | Action (owner decides) |
|---|---|---|---|
| Author/committer email | Personal Gmail address in commit `2fbb263` | **Privacy.** It becomes public on the first push and cannot be withdrawn afterwards | Before the first push, amend the author to the GitHub `noreply` address, and set `git config user.email` for this repo. It is safe now because nothing has been pushed |
| Commit history | One squashed commit (2026-11-15). Files date from 2026-11-09 | **Eligibility evidence.** No visible in-window development. Competitors show 87–100 commits | Commit each step from now on. Cite the 2026-11-09 Kiro session as the start date |
| `cobol/invoice.exe` | Embeds the absolute build path `C:\Users\<windows-user>\.kiro\crew\workspace\revive\…` | Low (it reveals the Windows username) | Optional rebuild from a relative path. Outputs are identical, but the protected hash changes, so re-baseline it |
| `.kiro/steering/project.md` | Names two other private projects | Low | Remove the line |
| Tracked junk | None. `__pycache__`, `.pytest_cache` and `backups/` are correctly ignored. The `git grep` scan found no secrets and no paths besides the exe | — | — |
| Rules | Official rules page returned 403 earlier. Deadline (4 Dec 2026, 2 pm PT), window, video and `/.kiro` requirements are all **UNVERIFIED** | **High** | Owner reads the rules signed in before anything else |
| Licence | MIT, holder "REVIVE contributors" | Low | Owner's choice |

---

## 8. Risks and blockers

| # | Risk | Severity | Mitigation |
|---|---|---|---|
| R1 | Rules unverified (Kiro requirement, window, hosted URL) | **Blocker** | Read signed in on day 1. Everything else depends on it |
| R2 | Most of the work has no Kiro trace | **High / possible eligibility** | §6 remedy. Do all new work in Kiro |
| R3 | "Resurrection" of COBOL written two weeks ago, with self-found "legacy defects" | **High (credibility)** | Say it first, before a judge does. Turn it into a strength: the COBOL was written *to* a spec (steering says banker's rounding and an overflow error), and REVIVE found that the compiled program does neither (HALF_UP, silent truncation D4). Stretch goal: run REVIVE on one real, licence-compatible public COBOL program (not CardDemo CBACT04C, which Coroner uses) |
| R4 | Judges cannot run it (Windows + GnuCOBOL, no URL) | **High** | Publish a static REPLAY page (evidence only, clearly labelled) as an artifact or GitHub Pages site. The live part is shown in the video. Optional: the container route in `docs/ARCHITECTURE.md`. Coroner has a live site |
| R5 | B1 stale score on clone; B2 e2e console crash | Medium | Fix in Kiro on day 1–2 (small) |
| R6 | 0.7–0.8 GB free RAM; runs pause | Medium | Keep the 1,000-case runs. Pre-record heavy runs. Close other apps while recording |
| R7 | Overclaiming ("proves", "real legacy") | Medium | README already hedges. Make sure the pitch says "real GnuCOBOL binary", not "real legacy program" |
| R8 | Scope creep with 12 days left | Medium | #3 is optional. Freeze features on 1 Dec |

---

## 9. Completion plan (today 22 Nov → deadline 4 Dec, reported 2 pm PT, UNVERIFIED)

| Dates | Work | Exit check |
|---|---|---|
| **Sat 22 – Sun 23 Nov** | Read rules signed in (R1). Decide the Kiro Crew vs Kiro IDE question. Install the Kiro IDE. Decide on the noreply email. Fix B1, B2 and B4 **in Kiro spec mode**; capture the hook firing | Rules checklist ticked. Hook recorded. 164+ tests pass from a fresh clone; UI shows 100% |
| **Mon 24 – Wed 26 Nov** | #1 Counterfactual replay (Kiro spec, EARS, task-by-task commits) | Every D2–D6 counterexample flips to byte-match under its switch. Report lists *proven* vs *unexplained* |
| **Thu 27 – Sun 30 Nov** | #2 Forensic Case File + verdict bundle + `verify_verdict.py` | A judge-style dry run: pick D4, see the delta and money, export a verdict, re-verify it from a clean clone |
| **Mon 1 Dec** | Feature freeze. #3 only if #1 and #2 are done. Write `docs/KIRO_USAGE.md` and refresh the README | Fresh-clone `verify_all` + e2e pass |
| **Tue 2 Dec** | Owner approves: fix the email, create the public repo, push. Publish the static REPLAY page | Public repo shows `/.kiro`, the licence and incremental history |
| **Wed 3 Dec** | Record the < 3 min video: thesis → M8 catch → D4 counterfactual → verdict → Kiro hook. Upload | Video public and under the limit |
| **Thu 4 Dec (morning)** | Fill and submit the Devpost form; buffer time | Submitted well before 2 pm PT |

Publishing, pushing and submitting are owner actions. Nothing in this plan was done by the assessor.

---

## 10. Recommendation

**Strengthen REVIVE.** The engine works and reproduces exactly. Its stance that the oracle can be wrong,
backed by counterfactual proof, is a position none of the inspected competitors take. The current risks are
about **process and presentation** (Kiro evidence, an honest framing of the COBOL's origin, judge
accessibility), not the core idea. A full redesign would spend the remaining 12 days rebuilding what already
works. Abandoning would be justified only if the rules require Kiro for the whole build and the Nov 13–15 work
is ruled ineligible. Check that first.
