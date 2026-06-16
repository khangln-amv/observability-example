# Victoria + Grafana vs OpenObserve — head-to-head

> **Last verified:** 2026-06-16. The synthesis doc. Read this first for a decision; drill into the per-stack docs for detail.
> This is a **spike-stage** comparison: feature/architecture facts are verified; the storage/compression/ergonomics verdicts are things YOU must measure on your own data. Claim tags: `[verified]` / `[vendor]` / `[measure]` (you must measure) / `[estimate]`.

## The real-world framing
The production decision is **all-in-one (OpenObserve)** vs **an LGTM-style component stack — but cost-optimized: Victoria + Grafana** (VictoriaMetrics replaces Prometheus/Mimir; VictoriaLogs replaces Loki/ES; VictoriaTraces or Tempo for traces; Grafana as the neutral pane). The Victoria components were chosen over canonical LGTM specifically for **minimum resource AND storage cost**:
- **VictoriaMetrics** — a perf/cost/scale upgrade over Prometheus and even Mimir. `[verified/widely-corroborated]`
- **VictoriaLogs** — streams (Loki-like) + per-entry **bloom-filter** searchability (lighter than Elasticsearch's inverted index) → fast full-text + structured + stream queries at much lower RAM/disk than Loki *and* ES. `[verified]`
- **VictoriaTraces** — the **weak link**: pre-1.0, and "the VL engine applied to traces" rather than a breakthrough. See `victoriatraces.md` and the trace sub-decision below.

## The two philosophies
| | **OpenObserve** | **Victoria + Grafana** |
|---|---|---|
| Shape | One binary: logs + metrics + traces + UI + alerting + RUM | Best-of-breed components + Grafana as the viewer |
| Operate | One thing to run, update, secure | Several things, but each simple, independent, lean |
| Query | SQL (+ PromQL, VRL) — one language across signals | MetricsQL / LogsQL / Jaeger-TraceQL — different per signal, viewed in Grafana |
| Maturity | GA across all three signals | VM/VL GA & battle-tested; **VictoriaTraces pre-1.0** |
| Resource weight | heavier (caches aggressively; 8 GB recommended) | leaner per component; this is the Victoria selling point |
| AI/MCP | MCP is Enterprise-only | free official MCP servers for VM/VL/VT |
`[verified]`

## Trace sub-decision (if you go Victoria + Grafana)
Traces are where the Victoria path is weakest. Choose the trace backend separately:
- **VictoriaTraces** — resource-cheap, unified ops, full-text span search, working `trace_id` log↔trace link; but **pre-1.0**, local-disk only, experimental TraceQL/Grafana. Best for **modest scale + risk tolerance**.
- **Tempo** — storage-cheap at scale (S3), mature TraceQL + Drilldown + metrics-from-traces + exemplars; heavier to run. Best for **large/long-retention or mission-critical** traces.
- Note: **OpenObserve's traces are GA with a service graph** — a point in the all-in-one's favor if traces matter. Full analysis: `victoriatraces.md`.

## Capability matrix
| Capability | OpenObserve | VictoriaMetrics | VictoriaLogs | VictoriaTraces |
|---|---|---|---|---|
| Logs | ✅ | — | ✅ | — |
| Metrics | ✅ | ✅ | — | — |
| Traces | ✅ (GA, service graph) | — | — | ⚠️ pre-1.0 |
| Query lang | SQL/PromQL/VRL | MetricsQL (PromQL+) | LogsQL | Jaeger API / LogsQL / partial TraceQL |
| Built-in UI | ✅ rich (dashboards, alerts, RUM, AI assistant) | ✅ vmui | ✅ vmui | ✅ vmui |
| Object storage (S3/R2) | ✅ supported | ❌ local disk only | ❌ (in dev, not GA) | ❌ |
| Byte-based disk cap | n/a (offload to S3) | ❌ time-retention only | ✅ `-retention.maxDiskSpaceUsageBytes` | ❌ |
| Downsampling | — | Enterprise-only | n/a | n/a |
| Official free MCP | ❌ (Enterprise-only) | ✅ | ✅ | ✅ |
| Alerting built-in | ✅ | via vmalert | via vmalert | — |
`[verified]`

## Resource weight (this spike's caps; CAPS, not reservations)
OpenObserve 4 GB · VictoriaMetrics 2 GB · VictoriaLogs 2 GB · (VictoriaTraces 1 GB) · collector 0.75 GB.
**OpenObserve is the heaviest** (docs recommend 8 GB; grabs ~50% RAM for cache). VM/VL are famously lean. This asymmetry is a real operational finding, not a misconfiguration. `[verified/estimate]` — confirm live with `docker stats` `[measure]`.

## What to actually measure (the spike's job)
1. **Disk / compression on identical data** — `docker system df -v`; compare `oo-data` vs `vl-data` after a few days on the SAME ingested logs. ⚠️ Keep **both on local disk** for this — OO-on-R2 ships bulk to the cloud and makes its local footprint misleadingly tiny (measure the R2 bucket, not `du`). `[measure]`
2. **Query ergonomics** — ask the SAME real questions in SQL vs LogsQL/MetricsQL. Which feels better for your team? `[measure]`
3. **UI/UX** — live tail, dashboards, alert setup, daily-driver feel. `[measure]`
4. **Resource use under your real ingest** — `docker stats` over days. `[measure]`
5. **Traces** — only if you add `--profile traces`; remember VictoriaTraces is pre-1.0 (see its doc). `[measure]`
6. **AI tooling** — VM/VL/VT have free official MCP servers; OO's is Enterprise-only. Matters if AI-assisted ops is part of the future. `[verified]`

## Decision heuristics (not conclusions — you must validate)
- **Want one tool, rich UI, traces today, willing to give it RAM (or offload to S3/R2):** lean OpenObserve.
- **Want minimal resource use, best-in-class metrics, byte-level disk control, free AI tooling, and you're OK running multiple components + multiple query languages:** lean Victoria.
- **Traces are critical and must be production-grade now:** OpenObserve (VictoriaTraces is pre-1.0).
- **Tightest disk budget:** VictoriaLogs has a true byte cap; OpenObserve can offload to R2; single-node VictoriaMetrics has neither (time-retention only).

## Sources
See each per-stack doc's Sources section. Cross-cutting research conducted 2026-06-16 against official docs/registries.
