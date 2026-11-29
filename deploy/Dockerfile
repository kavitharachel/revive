# REVIVE live demo image — PREPARED, NOT YET BUILT (no Docker on the development machine).
# See docs/DEPLOYMENT-LIVE.md. Build from the repository root:
#   docker build -f deploy/Dockerfile -t revive .
#   docker run --rm -p 8080:8080 --memory=1g --cpus=1 revive
FROM debian:trixie-slim
# Debian trixie ships gnucobol3 3.2-3 (same GnuCOBOL release, 3.2, as the Windows build) and
# nodejs (the js-python pair's legacy runtime; the gate re-checks its goldens with that Node).
RUN apt-get update \
 && apt-get install -y --no-install-recommends gnucobol3 python3 nodejs ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 revive
WORKDIR /app
COPY --chown=revive:revive . /app
USER revive
# Refuse any other GnuCOBOL release, then build the UNCHANGED invoice.cob with a relative
# source path (no build path embedded). Output binary: cobol/invoice (fuzz/cobol_platform.py).
RUN cobc --version | head -1 | grep -q ' 3\.2' \
 && cd cobol && cobc -x -o invoice invoice.cob
# The image is only valid if the Linux build reproduces the golden outputs, the 12 case-file
# verdicts, the challenge smoke test and the js-python goldens + smoke test (scripts/linux_gate.py exits non-zero otherwise).
RUN python3 scripts/linux_gate.py
EXPOSE 8080
# The allowed origin must be set to the real public URL at deploy time (see deploy/fly.toml).
CMD ["sh", "-c", "python3 server.py ${PORT:-8080} --host 0.0.0.0 --hosted --trust-proxy ${REVIVE_ALLOWED_ORIGIN:+--allowed-origin $REVIVE_ALLOWED_ORIGIN}"]
