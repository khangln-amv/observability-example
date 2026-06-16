# VictoriaMetrics (single-node) — stack reference

> **Last verified:** 2026-06-16 · **Describes version:** v1.145.0 · **Role:** metrics backend; also stores the cross-monitoring metrics for the whole spike.
> Claim tags: `[verified]` / `[vendor]` / `[estimate]`. VictoriaMetrics moves fast — re-verify quarterly.

## What it is
A fast, resource-efficient time-series database, PromQL-compatible (its query language **MetricsQL** is a PromQL superset). Single-node binary covers ingest + storage + query + a built-in UI (vmui). `[verified]`

## Image / pinning
- `victoriametrics/victoria-metrics:v1.145.0` (released ~2026-06-05). `[verified — tag API 200]`
- Long-term support lines if you want stability over features: **v1.136.x** and **v1.122.x**. `[verified]`
- Enterprise variants exist as `-enterprise` tags; the plain `vX.Y.Z` tag is OSS. `[verified]`

## Ingestion
- **Prometheus remote-write:** `POST /api/v1/write` — the most battle-tested path; this is what the spike's collector uses. `[verified]`
- **Native OTLP metrics:** `POST /opentelemetry/v1/metrics` (protobuf, supports `Content-Encoding: gzip`). Switch the collector to this if you want OTLP symmetry with the logs path. `[verified]`
- Also accepts InfluxDB, Graphite, OpenTSDB, CSV import, Prometheus scrape (`-promscrape.config`). `[verified]`

## Query
- **MetricsQL** (PromQL-compatible + extensions). API at `/api/v1/query`, `/api/v1/query_range`. `[verified]`
- Built-in UI **vmui** at `/vmui` (Top Queries, query tracing, downsampling/retention-filter debuggers). `[verified]`

## Storage & disk control (important for SSD-constrained hosts)
- Data at `-storageDataPath`. LSM-ish; batches writes into large sequential merges → **HDD/low-IOPS friendly**. `[verified/vendor]`
- ⚠️ **No byte-based disk cap in single-node OSS.** There is **no** `-retention.maxDiskSpaceUsageBytes` (that flag is VictoriaLogs-only). You bound disk only by:
  - `-retentionPeriod` (default **31d**) — time-based deletion. **This is your main lever.**
  - `-storage.minFreeDiskSpaceBytes` (default 100MB) — when free space drops below it, VM goes **read-only and stops ingesting** (it does **not** evict old data to make room).
  `[verified]`
- Keep **≥20% free** on the data path or merges stall, slowing ingest and queries. `[verified]`
- **Downsampling is Enterprise-only.** For OSS rollups use streaming aggregation or vmalert recording rules. `[verified]`

## Resource footprint
- Very light: a single-node at low ingest comfortably runs in a few hundred MB. The spike's 2 GB cap is generous. `[verified/estimate]`
- ⚠️ `-memory.allowedPercent` is computed against the **HOST** RAM, not the container's cgroup limit. Under a Docker memory cap, set **`-memory.allowedBytes`** explicitly (the spike sets `1800MB` under a 2 GB cap). `[verified]`

## Self-metrics
- Prometheus metrics at `/metrics` (always on). `-selfScrapeInterval` makes VM scrape itself too. `[verified]`

## MCP server (AI tooling)
- **Official:** `github.com/VictoriaMetrics-Community/mcp-victoriametrics`. Docker image `ghcr.io/victoriametrics/mcp-victoriametrics`. `[verified]`
- Env: `VM_INSTANCE_ENTRYPOINT` (e.g. `http://host.docker.internal:8428`), `VM_INSTANCE_TYPE=single`, optional `VM_INSTANCE_BEARER_TOKEN`. Modes: stdio (default) / sse / http via `MCP_SERVER_MODE`. `[verified]`
- Tools: `query`, `query_range`, `metrics`, `labels`, `label_values`, `series`, `tsdb_status` (cardinality), `top_queries`, `explain_query`, `rules`, `alerts`, `flags`, `documentation` (embedded VM docs). `[verified]`
- Zero-setup smoke test endpoint: `https://play-mcp.victoriametrics.com/mcp`. `[verified]`

## Notable recent features (≤6 months)
Prometheus **native histogram** ingestion (v1.143), `vm_fs_info` metric, JWT-claim placeholders for header multitenancy, vmui Top-Queries/null-handling improvements. `[verified]`

## Gotchas checklist
- [ ] Set `-memory.allowedBytes` under a container cap (percent is vs host RAM).
- [ ] No byte cap — bound disk via `-retentionPeriod` + `-storage.minFreeDiskSpaceBytes` (the latter halts ingest, doesn't evict).
- [ ] Don't expect downsampling in OSS.
- [ ] Keep ≥20% disk free.

## Sources
- Releases: https://github.com/VictoriaMetrics/VictoriaMetrics/releases
- Single-node docs: https://docs.victoriametrics.com/victoriametrics/single-server-victoriametrics/
- Prometheus integ: https://docs.victoriametrics.com/victoriametrics/integrations/prometheus/
- OTLP integ: https://docs.victoriametrics.com/victoriametrics/integrations/opentelemetry/
- Best practices (HDD, ≥20% free): https://docs.victoriametrics.com/victoriametrics/bestpractices/
- LTS: https://docs.victoriametrics.com/victoriametrics/lts-releases/
- MCP: https://github.com/VictoriaMetrics-Community/mcp-victoriametrics
