# Live backend on Render's free plan — investigation and prepared configuration (2026-12-01)

Prepared by **Claude Code**. **Not deployed.** No Render account was created, no payment method
added, nothing activated. Config: `render.yaml` (repository root). Probe: `scripts/constrained_probe.py`,
`.github/workflows/constrained-probe.yml` (manual only).

## 1. What Render's own documentation says (read 2026-12-01)

Sources: render.com/docs/free, /pricing, /docker, /blueprint-spec, /web-services (/docs/billing: 404).

| Question | Documented answer | Status |
|---|---|---|
| Free web service size | 0.1 CPU, 512 MB RAM | stated |
| Docker on the free plan | Docker deploys "fully supported"; free-plan limits list does **not** exclude Docker; no page says "Docker allowed on free" explicitly | **not explicitly stated** — confirm in the dashboard |
| Idle spin-down / cold start | spins down after 15 min without inbound traffic; spin-up "about one minute"; filesystem changes lost | stated |
| Hours | 750 free instance hours per workspace per month; then all free services suspended until next month | stated |
| Bandwidth / build minutes over the free allowance | billed **only if a payment method exists**; without one, Render **suspends** free services (bandwidth) or **disables new builds** (build minutes) for the rest of the month | stated |
| Payment card required to sign up / create a free service | not stated on any page read | **unknown — verify at sign-up; stop if a card is requested** |
| HTTP request timeout | not stated on any page read | unknown — REVIVE does not depend on it (see §3) |
| Other limits | may restart at any time; single instance; no persistent disk; no SSH/shell; outbound SMTP blocked; rollback to last 2 deploys | stated |
| Port | bind `0.0.0.0` on `$PORT` (default 10000) | stated — the Dockerfile CMD uses `${PORT:-8080}` |

## 2. Measured: the real image under the free-plan size (simulation on GitHub hardware)

Run https://github.com/kavitharachel/revive/actions/runs/46587013248 — `docker run --cpus=0.1
--memory=512m`, hosted mode, every sealed card played through the HTTP API as the UI does.
Cap enforced: cgroup `cpu.max = 10000 100000`, `memory.max = 536870912`; a CPU-bound loop ran
**8–10× slower** inside the container than outside.

| Pair | Cards | Same verdict as recorded evidence | Slowest card (wall) | Peak container memory | Container start → healthy |
|---|---|---|---|---|---|
| COBOL → Python | 27 | **27 / 27** | 9.2 s | 27.4 MiB | 3.2 s |
| JavaScript → Python | 16 | **16 / 16** | 9.2 s | 40.3 MiB | 3.0 s |

Live case file (D4, canonical): 0.5 s, APPROVED_DIVERGENCE. No OOM, no restart. Evidence:
`evidence/constrained-probe-cobol-python-20261201T060012Z.json`,
`evidence/constrained-probe-js-python-20261201T060018Z.json`. A first run (46586536973) gave the same
43/43 agreement (max 12.2 s).

**Limits of this measurement.** GitHub's CPU is not Render's; 0.1 of a slower core would be slower.
Memory was sampled every 2 s (short peaks can be missed). Render's ~1 min cold start, proxy and network
were **not** measured. Card wall times have 1 s polling granularity. The server's own card limit is 120 s
— the slowest card used < 8 % of it.

## 3. Security of the public live mode (`--hosted`, already in `server.py`)

* Route allowlist: UI, health, saved evidence, trace, case file, blind challenge. `/api/compare` and
  `/api/demo` are refused. **No route accepts code, a path, a patch or a shell command**; ports are
  catalogue ids; records are data (80-column, ≤ 200 records, 64 KB body, 10 s subprocess timeout).
* One lock serialises trace/case-file runs (409 when busy); one challenge at a time; nothing is written.
* Container runs as non-root uid 10001. CORS: only the origin in `REVIVE_ALLOWED_ORIGIN`.
* Known weakness: the per-client rate limit trusts `X-Forwarded-For` (`--trust-proxy`); a client can
  forge it (the probe did, to play 27 cards). The locks are the hard bound — worst case is one user
  keeping the instance busy, i.e. denial of service, not code execution.
* No unrestricted code execution is exposed.

## 4. Owner steps (only after approval; zero cost)

1. Sign up at render.com **without** adding a payment method. If a card is required → stop; keep the
   replay URL as the app URL.
2. New → Blueprint → this repository (`render.yaml`: docker, `plan: free`, region singapore,
   `autoDeployTrigger: off`). If the free plan is not offered for Docker → stop.
3. First deploy; note the URL (e.g. `https://revive-live.onrender.com`); set `REVIVE_ALLOWED_ORIGIN`
   to exactly that origin; redeploy.
4. Verify: `/health` shows `"hosted": true, "platform": "linux"`; run
   `python scripts/constrained_probe.py --base <URL> --pair js-python --limit 3 --out x.json`
   (3 cards, inside the courtesy limit) and compare with the recorded verdicts.
5. Label it **LIVE (free tier, may take ~1 min to wake)** in README and Devpost. Keep the Pages
   replay URL as the always-on fallback.

## 5. Recommendation

Feasible at zero cost **if** Render accepts a card-free Docker service on the free plan — the
REVIVE workload fits the size with a wide margin (43/43 verdicts, ≤ 9.2 s/card, ≤ 41 MiB at a
proven 0.1-CPU cap). The two unknowns (card at sign-up, Docker on free) can only be settled by the
owner in the Render dashboard; both have a clean stop.
