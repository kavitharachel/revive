# REVIVE live demo image — PREPARED, NOT YET BUILT OR TESTED (see docs/DEPLOYMENT-LIVE.md).
# Requires the platform-aware oracle/server changes listed there before it can work.
FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends gnucobol python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 revive
WORKDIR /app
COPY --chown=revive:revive . /app
USER revive
# Linux build of the UNCHANGED invoice.cob, with a relative source path (no build path embedded).
RUN cd cobol && cobc -x -o invoice invoice.cob && cobc --version | head -1
# The image is only valid if the Linux build reproduces the golden outputs and verdicts.
RUN python3 scripts/linux_gate.py
EXPOSE 8080
CMD ["python3", "server.py", "--host", "0.0.0.0", "--port", "8080", "--hosted"]
