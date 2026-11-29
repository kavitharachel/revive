# Live deployment with real COBOL execution

Status 2026-11-29: **code implemented and tested on Windows; Linux image prepared but NOT built,
NOT run, NOT deployed.** This machine has no Docker and WSL is not installed (`wsl --status`:
"not installed"), so nothing below has run on Linux. Since 2026-11-29 the image also installs
Debian's `nodejs` and the gate also checks the js-python pair (3 goldens re-captured live by the
image's Node and compared, plus JM1 → PORT_DEFECT and FIX-FLOAT_MONEY → APPROVED_DIVERGENCE).
Ways to get a real Linux build, each needing the owner: (a) `fly deploy --build-only` on Fly's
remote builder (needs the Fly account; builds are currently free, no machine is started);
(b) enable WSL 2 (`wsl --install`, admin + reboot) and install Docker or build natively in Debian;
(c) a GitHub Actions run after the repository is pushed. The official rules also require "a URL to
your functional application", so a hosted instance is effectively part of the submission. Deploying needs the owner's approval, a hosting account and a cost decision. A static
replay page is not enough: the Blind Challenge must run the real GnuCOBOL binary for every judge.

## What is implemented (and how it was checked)

| Part | File | Checked how |
|---|---|---|
| Platform layer: binary path, runtime staging, COB_* env, `cobc` path, free memory | `fuzz/cobol_platform.py` | Windows: full suite (283 tests) + 27-card run use it. Linux branch: **not executed** |
| Oracle and server use the platform layer (Windows behaviour unchanged) | `fuzz/oracle.py`, `server.py`, `fuzz/casefile.py` | same suite; case-file key stays `cobol/invoice.exe` on Windows |
| Hosted mode: `--hosted`, `--host`, `--allowed-origin`, `--trust-proxy`, `PORT` env | `server.py` | `tests/test_hosted.py` (5 tests) |
| Build gate: golden outputs, 12 case-file verdicts, challenge smoke | `scripts/linux_gate.py` | run on Windows against `invoice.exe` (result in the commit message / TEST-REPORT); **not run on Linux** |
| Image | `deploy/Dockerfile`, `.dockerignore` | **not built** |
| Fly.io config | `deploy/fly.toml` | **not deployed** |

### Hosted-mode controls (server.py)

* Binding to anything other than 127.0.0.1 is refused unless `--hosted` is given.
* Only an allowlist of routes answers: UI, `/health`, saved evidence, `/api/trace`,
  `/api/casefile` (catalogue port ids only) and the Blind Challenge. `/api/compare` and `/api/demo`
  return 404. No route accepts code; no route writes files.
* Concurrency: trace and case-file POSTs share one lock (HTTP 409 when busy); the challenge allows
  one run at a time (409). So at most **two** COBOL users run at once on one instance.
* Rate limit per client (sliding 10 min window): 40 POSTs, of which at most 6 challenge starts
  (HTTP 429). With `--trust-proxy` the client is the first `X-Forwarded-For` entry, which a client
  can forge, so this is a courtesy limit; the locks are the hard bound.
* POST origins: local origins plus each `--allowed-origin` (the public URL). Others get 403.
* Threaded HTTP server in hosted mode (status polling is not blocked by a running case file).

## Resource needs (measured locally, Windows, 8 GB laptop)

* Per card: 1.3–23 s wall time, up to ~190 COBOL runs (`evidence/challenge-results-*.json`).
* Memory: the Python process plus one short-lived COBOL process; free system memory stayed
  above ~670 MB during the 27-card run on this laptop. 1 GB for the container is the planned size;
  **the Linux footprint has not been measured.**

## Hosting options (prices are public list prices; re-checked 2026-11-29; confirm before approving)

| Option | Fit | Estimated cost |
|---|---|---|
| **Fly.io, one 1 GB shared-CPU machine, always on** (recommended) | Runs a Dockerfile as is; one machine; `auto_stop_machines="off"` keeps in-memory runs alive; per-machine request concurrency limit | **US$6.70 or US$8.78 / month** — Fly's two official pages disagree (below). Either is under a US$10 cap |

### Fly.io cost breakdown (official pages read 2026-11-29)

| Item | REVIVE needs | Price | Monthly |
|---|---|---|---|
| Machine, 1 GB RAM, shared CPU, running 30 days, iad/ewr | 1 | docs.fly.io/about/pricing: "shared-cpu-1x with 1GB RAM — $6.70/month"; fly.io/pricing-update ("effective October 1, 2026"): 1 GB preset $8.78 | $6.70–$8.78 |
| Volumes | none (no persistent data) | $0.15/GB-month | $0 |
| Stopped-machine rootfs | none (never stopped during judging) | $0.15/GB-month | $0 |
| IPv4 | shared IPv4 (free) is enough for HTTPS | dedicated $2/month, not needed | $0 |
| Egress, North America/Europe | UI ~0.1 MB per page load + polling; even 5 GB | $0.02/GB | ≈ $0.10 |
| Remote builder / registry | image builds | "currently no charge" (docs) | $0 |
| **Total** | | | **≈ $6.80–$8.90** |

* Fly requires a credit card on file. The docs mention a Free plan with $5 of usage a month for a
  personal organisation, which could lower the bill; not relied on here.
* **Not measured:** whether 512 MB would suffice (it would halve the cost). Measure the container's
  peak memory during a 27-card run before choosing it.
* The figures do not include tax. The live dashboard/calculator (fly.io/calculator) is the price
  that will actually be charged.
| Google Cloud Run, 1 vCPU / 1 GiB, max instances 1, min instances 1, CPU always allocated | Works, but needs both settings or background challenge threads are throttled | roughly US$45–55 / month always on (us-central1 list: $0.000018 per vCPU-s, $0.000002 per GiB-s, minus free tier) |
| Small VM (any provider) | Most control, most setup | similar to Fly.io, plus maintenance |

Recommendation: **Fly.io, single machine, only for the judging window**, then destroy it. Cost
for a two-week window is about half the monthly figure.

## Steps once approved (the owner does the account parts)

1. Owner: create or sign in to a Fly.io account and install `flyctl` (`winget install flyctl` or
   the official installer); `fly auth login` is the owner's own browser sign-in.
2. Edit `deploy/fly.toml`: app name and `--allowed-origin` (the real `https://<app>.fly.dev`).
3. From the repository root: `fly launch --no-deploy --copy-config --config deploy/fly.toml`,
   then `fly deploy --config deploy/fly.toml --dockerfile deploy/Dockerfile --ha=false`
   (one machine). The build fails unless `scripts/linux_gate.py` passes inside the image.
4. Open `https://<app>.fly.dev/health` (expects `"platform": "linux", "hosted": true`), play one
   card, and only then share the URL.
5. After judging: `fly apps destroy <app>`.

## Not assumed

* **Cross-platform equivalence.** The Linux binary is a different build of the same source. The
  gate must show identical golden outputs and verdicts; if any differ the hosted demo is not
  published (or is clearly labelled), and the difference is reported.
* `tests/test_differential.py` and some scripts still look for the Windows binary; on Linux the gate
  is the check, not the full Windows suite.

## Fallback if hosting is not approved

Judges run it locally (Windows + GnuCOBOL via Chocolatey: `choco install gnucobol`, then
`python server.py`), and the video shows a live run. The saved per-card results
(`evidence/challenge-results-*.json`, `evidence/challenge-runs/`) are the record of real runs.
