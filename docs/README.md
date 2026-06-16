# Observability spike — knowledge base

This `docs/` folder is the durable record of an evaluation comparing **OpenObserve**
against the **VictoriaMetrics stack** (VictoriaMetrics + VictoriaLogs + VictoriaTraces),
fed by a single OpenTelemetry Collector. It is written to be picked up by **any future
session — different model, different AI, or a human teammate** — without prior context.

If this evaluation goes well, this stack is a **production candidate**. Treat these
docs as the source of truth for *what was verified and when*.

## Read order
1. **`comparison.md`** — the head-to-head + decision heuristics. Start here.
2. Per-stack references — exact versions, endpoints, flags, gotchas, MCP:
   - `openobserve.md`
   - `victoriametrics.md`
   - `victorialogs.md`
   - `victoriatraces.md` (pre-1.0 — has a maturity warning)
   - `otel-collector.md` (the fan-out hub + config gotchas)
3. **`operations.md`** — running it on the target laptop: RAM, SSD-only storage, R2,
   Cloudflare Tunnel, Grafana-as-viewer, MCP servers.
4. The repo root **`../README.md`** — quick start: run / test / commands.

## Architecture
```
                    ┌──────────────────────────────────────────┐
   apps / tools ───▶│  OTel Collector (contrib)  :4317 / :4318  │
   (OTLP)           │  fan-out + redaction + memory_limiter     │
                    └───┬───────────┬───────────┬───────────────┘
              logs+mtrx │     logs  │   metrics │  traces
                  +trace▼           ▼           ▼
            ┌───────────────┐ ┌──────────┐ ┌───────────────┐ ┌──────────────────┐
            │  OpenObserve  │ │ Victoria │ │ Victoria      │ │ VictoriaTraces   │
            │ logs+mtrx+trc │ │  Logs    │ │ Metrics       │ │ (opt, pre-1.0)   │
            │   :5080       │ │  :9428   │ │  :8428        │ │   :10428         │
            └───────────────┘ └──────────┘ └───────────────┘ └──────────────────┘
            (+ collector scrapes each /metrics → both metric stores = cross-monitoring)
            (+ optional Grafana :3000 as a neutral viewer · optional cloudflared tunnel)
```

## Pinned versions (verified 2026-06-16)
| Component | Image | Tag |
|---|---|---|
| OpenObserve (OSS) | `public.ecr.aws/zinclabs/openobserve` | `v0.90.3` |
| VictoriaMetrics | `victoriametrics/victoria-metrics` | `v1.145.0` |
| VictoriaLogs | `victoriametrics/victoria-logs` | `v1.50.0` |
| VictoriaTraces (opt) | `victoriametrics/victoria-traces` | `v0.9.2` (pre-1.0) |
| OTel Collector contrib | `otel/opentelemetry-collector-contrib` | `0.154.0` |
| Grafana (opt) | `grafana/grafana` | `latest` (pin before prod) |

## Conventions for these docs (so they stay trustworthy)
- Every doc has a **`Last verified:` date** and the **version it describes**.
- Claims are tagged:
  - `[verified]` — checked against official docs or the registry on the verify date.
  - `[vendor]` — the vendor's own benchmark/claim (not independently confirmed).
  - `[measure]` — a verdict YOU must produce by measuring on your data; not a fact.
  - `[estimate]` — engineering judgment.
- Each doc lists **Sources** (official URLs) and, where relevant, **how to re-verify**
  (e.g. the `otelcol validate` command, registry tag-API checks).

## How to re-verify when picking this up later
- **Image tags exist?** `curl -s -o /dev/null -w "%{http_code}" https://hub.docker.com/v2/repositories/<repo>/tags/<tag>` → `200`.
- **Collector config valid?** `docker run --rm -v "$PWD/config.yaml:/etc/otel/config.yaml:ro" otel/opentelemetry-collector-contrib:<tag> validate --config=/etc/otel/config.yaml`.
- **Compose valid?** `docker compose config -q` (add `--profile tunnel --profile traces --profile grafana` to check the opt-ins).
- These stacks (esp. Victoria) ship fast — anything in here older than ~3 months deserves a fresh check before a prod decision.

## Status of this evaluation
Spike stage. Architecture, versions, endpoints, and limits are **verified and corrected**.
The actual storage/compression/ergonomics verdicts are **still to be measured** — see the
`[measure]` items in `comparison.md`.
