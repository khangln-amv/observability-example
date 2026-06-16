# VictoriaTraces — stack reference

> **Last verified:** 2026-06-16 · **Describes version:** v0.9.2 · **Role:** OPTIONAL traces backend; the Victoria-side counterpart to OpenObserve traces.
> Claim tags: `[verified]` / `[vendor]` / `[estimate]`.
> ⚠️ **MATURITY: PRE-1.0 / "work in progress".** Read the maturity section before relying on it.

## What it is
VictoriaMetrics' distributed-tracing backend, sharing the VictoriaLogs storage engine. It is the answer to "does Victoria have a trace story now?" — **yes, but it's young.** `[verified]`

## Architecture — the VictoriaLogs engine applied to traces (NOT a new paradigm)
Per the vendor's own dev-note, VictoriaTraces is **~99% VictoriaLogs code**. `[vendor]` Spans are ingested as OTLP and **flattened into structured log events** (fields namespaced `resource_attr:` / `scope_attr:` / `span_attr:`, plus a computed `duration`); stream fields are `service.name` + span `name`; and **every field is bloom-indexed** — the exact VictoriaLogs design (streams like Loki + per-field bloom filters instead of an inverted index). `[verified]`

Implications:
- **Strong ad-hoc + full-text span search out of the box** (all fields indexed) — an edge over Tempo (which indexes almost nothing by design and scans Parquet) and Cassandra-backed Jaeger (weak attribute search), without Elasticsearch's index cost. `[analysis]`
- **Lean RAM/CPU + small on-disk size**, same engine as VM/VL. `[verified/vendor]`
- ⚠️ **`trace_id` is NOT a stream field** (too high-cardinality). Trace-by-ID lookup walks back in time windows (`trace_id_lookbehind_step`, default 7d) and can degrade toward a scan if time isn't constrained. This awkward spot is a *consequence* of reusing a log engine not built around trace-ID retrieval. `[verified]`

**Verdict on "is it groundbreaking like VM/VL?": No — evolutionary, not a new paradigm.** VM was a new TSDB design vs Prometheus; VL was a distinctive logs design vs Loki/ES. VictoriaTraces is *reuse* of the VL engine, not a trace-specific breakthrough. The value is getting VL's efficiency for free in the trace domain. `[analysis]`

## ⚠️ Maturity — read this first
- The repo README explicitly states it is **"currently a work in progress"** and that **"on-disk data structures and API endpoints may change and may not be backward compatible."** `[verified]`
- Version line is **0.x** (v0.9.2), i.e. pre-1.0. No formal GA/beta badge, but treat it as **beta/early**. `[verified]`
- **Verdict:** fine to **demo and compare** today (OTLP in, Jaeger UI + Grafana out, low footprint). **NOT** a safe long-term trace store yet — a version bump could break stored data or APIs. Pin the exact tag; never use `:latest`. For a prod decision, weigh this against OpenObserve traces, which are GA. `[estimate, grounded in vendor's own WIP warning]`

## Image / pinning
- `victoriametrics/victoria-traces:v0.9.2` (released ~2026-06-01; mirror `quay.io/victoriametrics/victoria-traces`). Repo name has a hyphen: `victoria-traces`. `[verified — tag API 200]`

## Ingestion
- **OTLP only.** OTLP/HTTP: `POST /insert/opentelemetry/v1/traces` (default port **10428**). OTLP/gRPC on `:4317`. `[verified]`
- ⚠️ **No native Jaeger or Zipkin ingest** — Jaeger appears only on the query side. Your collector must export OTLP. `[verified]`

## Query
- **Jaeger Query API** (`/select/jaeger/api/...`), **LogsQL** (`/select/logsql/query`), and **Grafana Tempo HTTP API (experimental, partial TraceQL)**. `[verified]`
- Native UI: vmui at `/select/vmui` (Group/Table/JSON). Also queryable from **Grafana via the Jaeger datasource** (stable) or Tempo datasource (experimental). `[verified]`

## Storage / footprint
- Single-node, **no external storage deps** (no object store / ClickHouse / ES). Same disk flags as VL (`-retentionPeriod`, `-storage.minFreeDiskSpaceBytes`). `[verified]`
- Vendor benchmark: **"up to 3.7× less RAM and 2.6× less CPU than Grafana Tempo."** Treat as vendor-reported. `[vendor]`

## MCP server (AI tooling)
- **Official:** `github.com/VictoriaMetrics-Community/mcp-victoriatraces` (v1.5.0). Tools: `documentation`, `services`, `service_names`, `traces`, `trace` (by id), `dependencies` (service graph). `[verified]`

## How it's wired in this repo
- Opt-in: `docker compose --profile traces up -d` starts **VictoriaTraces + Grafana Tempo** (both in the `traces` profile) for a direct A/B.
- Uncomment the `otlphttp/victoriatraces` and `otlp/tempo` exporters in `config.yaml` and the 3-way `traces` pipeline → the collector fans each trace to **OpenObserve + VictoriaTraces + Tempo** (identical spans). `[this repo]`
- Compare in Grafana: VictoriaTraces (Jaeger, stable), VictoriaTraces (Tempo, experimental), and Tempo — switch via Explore's datasource picker, or a `tempo`-type dashboard variable. See `operations.md` and the README "Trace A/B". `[this repo]`

## vs Tempo / Jaeger (honest comparison)
| Dimension | VictoriaTraces | Grafana Tempo | Jaeger |
|---|---|---|---|
| Maturity | v0.9.2, WIP, no-backward-compat warning | mature/GA | CNCF **graduated** |
| Storage | **local/block disk only** | **object storage (S3)**; Tempo 3.0 (Jun 2026) removed RF3 → 1 copy | Cassandra / Elasticsearch |
| "Cheap" how | **resource-cheap** (low RAM/CPU) | **storage-cheap at scale** (S3 ~$0.02/GB/mo) | not cheap (heavy backend) |
| Ad-hoc/full-text span search | **strong** (all fields bloom-indexed) | scan-based (TraceQL over Parquet) | ES=strong, Cassandra=weak |
| TraceQL / Grafana | **experimental, incomplete** | native, GA TraceQL + Drilldown + TraceQL-metrics | Jaeger UI; v2 = OTel-Collector distro |
| Metrics→trace correlation | **weak — VM has no exemplars** | strong (exemplars + metrics-generator) | backend-dependent |
| Ingest formats | **OTLP only** | OTLP + others | multiple |
| Durability | DIY active-active fan-out | Kafka / replication | backend-native |
`[verified/analysis]`

Key framings:
- **"resource-cheap" (VictoriaTraces) vs "storage-cheap at scale" (Tempo via S3).** Modest volume/retention → VictoriaTraces likely wins on footprint + ops. Large/long retention → Tempo's object-storage economics likely win. `[analysis]`
- The **"3.7× less RAM / 2.6× less CPU than Tempo"** claim is **vendor-only**, a single setup, on the pre-standalone engine, and **likely stale vs Tempo 3.0** (which re-architected the parts that inflated Tempo RAM). Directionally plausible, not proven. `[vendor → flagged]`
- No native multi-tenant authz (front with `vmauth`). `[verified]`

## "In conjunction with VM + VL" — real but partial
- **Real:** one engine, one ops model, zero new infra, one resource profile. **logs→traces correlation works today** — the VictoriaLogs Grafana datasource auto-detects `trace_id` and links to a Jaeger datasource (→ VictoriaTraces). `[verified]`
- **Overstated:** "one query language across logs+traces" is true only as a *substrate* (traces are LogsQL-queryable internally), but trace *visualization* still uses the Jaeger/Tempo UI in Grafana, not LogsQL. And **metrics→traces is weak** (VM has no exemplars). `[verified]`

## Bottom line
Traces are the signal where the Victoria path is currently **weakest** (pre-1.0) — note OpenObserve's traces are GA with a service graph. If going Victoria + Grafana: **pilot VictoriaTraces** for the efficiency/ops upside and the working `trace_id` link, but **keep Tempo as the fallback**; don't bet mission-critical or high-volume/long-retention traces on a 0.x with a breaking-change warning. Re-evaluate at **object storage + stable 1.0**. `[analysis]`

### Extra sources (trace comparison)
- Dev-note (architecture + benchmark): https://victoriametrics.com/blog/dev-note-distributed-tracing-with-victorialogs/
- Key concepts (span→log mapping): https://docs.victoriametrics.com/victoriatraces/keyconcepts/
- Tempo 3.0: https://grafana.com/blog/tempo-3-0-release-all-the-latest-features/  ·  Tempo architecture: https://grafana.com/docs/tempo/latest/introduction/architecture/
- Jaeger v2 (CNCF): https://www.cncf.io/blog/2024/11/12/jaeger-v2-released-opentelemetry-in-the-core/

## Sources
- Repo (WIP warning): https://github.com/VictoriaMetrics/VictoriaTraces
- Releases: https://github.com/VictoriaMetrics/VictoriaTraces/releases/
- Docs: https://docs.victoriametrics.com/victoriatraces/
- Ingestion: https://docs.victoriametrics.com/victoriatraces/data-ingestion/opentelemetry/
- Querying: https://docs.victoriametrics.com/victoriatraces/querying/
- MCP: https://github.com/VictoriaMetrics-Community/mcp-victoriatraces
