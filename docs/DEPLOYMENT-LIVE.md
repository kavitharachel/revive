# Live deployment with real COBOL execution — approach (NOT YET EXECUTED)

Status 2026-11-28: **prepared, not built, not deployed.** This machine has no Docker and no WSL
Linux distribution, so nothing below has been run. Deploying needs the owner's approval, an account
with a hosting provider and a decision on cost. A static replay page is not enough: the Blind
Challenge must run the real GnuCOBOL binary for every judge.

## What has to run on the server

| Part | Why |
|---|---|
| GnuCOBOL 3.2 runtime + `cobc` | The oracle is the compiled `invoice.cob`; every challenge runs it 25–280 times |
| Python 3.11 (standard library only) | Server, discovery engine, port, isolated shadow worker |
| ~1 GB RAM, 1 vCPU, one long-lived instance | A run takes 10–80 s in a background thread; the UI polls that same instance |

## Target: one container, one instance

```
Dockerfile (prepared: deploy/Dockerfile)
  FROM debian:trixie-slim            # ships gnucobol 3.2 (verify at build: cobc --version)
  apt-get install gnucobol python3
  COPY repo -> /app ; non-root user
  RUN cd cobol && cobc -x -o invoice invoice.cob     # Linux build from the UNCHANGED source
  RUN python3 scripts/linux_gate.py                  # must pass, else the image is not built:
        - 4 golden outputs byte-for-byte
        - 12 case-file verdicts (evidence/casefiles) unchanged
        - challenge smoke: M8 -> PORT_DEFECT, FIX-PIC9_8V99_WRAP -> APPROVED_DIVERGENCE
  CMD python3 server.py --host 0.0.0.0 --port 8080 --hosted
```

Provider options (any that runs a container with a public HTTPS URL): Fly.io, Render, Railway,
Google Cloud Run, AWS App Runner, or a small VM. Settings that matter, whichever is chosen:

* exactly **one** instance (runs are held in memory; polling must reach the same instance);
* **CPU always allocated** (on Cloud Run the default throttles background threads after a response);
* a minimum of one warm instance during judging (cold start + first COBOL run otherwise adds seconds).

## Code changes still needed (not made yet)

1. `fuzz/oracle.py`, `server.py`: platform-aware COBOL paths. Today they assume Windows
   (`C:\ProgramData\chocolatey\...`, `invoice.exe`, copying `libcob-4.dll` etc.). On Linux: binary
   `cobol/invoice`, no DLL copying, `COB_*` variables from the package defaults. Windows behaviour
   must stay identical (current tests are the guard).
2. `server.py --hosted`: bind address and allowed origins from flags/environment (today: 127.0.0.1
   and localhost origins only); in hosted mode expose only read-only evidence, the case file for
   saved counterexamples and the Blind Challenge (catalogue ports only — no free text is ever
   executed), keep the one-run-at-a-time lock, add a per-client rate limit and never write files.
3. `scripts/linux_gate.py`: the build gate above.
4. **Cross-platform equivalence is not assumed.** The Linux-built binary is a different build of the
   same source; the gate must show identical golden outputs and verdicts before the URL is shared.
   If any output differs, the hosted demo is labelled as such or not published.

## What the owner must decide / do

1. Approve deploying at all, and choose the provider (cost: a single small instance).
2. Create or sign in to the provider account (Claude cannot create accounts or enter credentials).
3. Approve the public URL being shared with judges.

## Fallback if hosting is not approved

Judges can run it locally (Windows + GnuCOBOL via Chocolatey: `choco install gnucobol`, then
`python server.py`), and the video shows a live run. The saved run of every card
(`evidence/challenge-results-*.json`) is the record of real results.
