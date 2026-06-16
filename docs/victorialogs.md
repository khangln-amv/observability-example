# VictoriaLogs — stack reference

> **Last verified:** 2026-06-16 · **Describes version:** v1.50.0 · **Role:** logs backend; the direct head-to-head against OpenObserve for logs.
> Claim tags: `[verified]` / `[vendor]` / `[estimate]`. Re-verify quarterly.

## What it is
A logs database from the VictoriaMetrics team, with its own query language **LogsQL** and a vmui-style UI. Same storage-engine family as VictoriaMetrics (efficient, columnar, append-heavy). `[verified]`

## Image / pinning
- `victoriametrics/victoria-logs:v1.50.0` (released ~2026-04-14). Plain `vX.Y.Z` tags; no `-victorialogs` suffix. `[verified — tag API 200]`

## Ingestion
- **OTLP logs (used by the spike):** `POST /insert/opentelemetry/v1/logs` — **still current/correct**. `[verified]`
- Useful optional HTTP headers: `VL-Stream-Fields` (define stream fields so logs aren't collapsed into one default stream — **materially better query ergonomics**), `VL-Msg-Field`, `VL-Time-Field`, `VL-Ignore-Fields`, `VL-Extra-Fields`. Tenancy via `AccountID`/`ProjectID` headers (default tenant `0:0`). `[verified]`
- Other ingest protocols: Elasticsearch/OpenSearch `_bulk`, Loki push, JSON stream (`/insert/jsonline`), native, journald, syslog/rsyslog/syslog-ng, Datadog, and **Splunk (new in v1.50.0)**. `[verified]`
- ⚠️ **Logs only — VictoriaLogs does NOT ingest metrics** (that's VictoriaMetrics' job). `[verified]`

## Query
- **LogsQL** + UI at `/select/vmui`. Query API at `/select/logsql/query`. `[verified]`
- Recent LogsQL: `switch(case…,default…)` stats, `json_array_contains_any`, multi-field prefix `field_prefix*:filter`. UI: stream-field sidebar filtering, CSV export, column resize/reorder, live tailing + stream context. `[verified]`

## Storage & disk control (best of the set for SSD limits)
- Data at `-storageDataPath`; recommends ext4; HDD-friendly like VM. `[verified]`
- ✅ **Has a byte cap:** `-retention.maxDiskSpaceUsageBytes` (and `-retention.maxDiskUsagePercent`) — evicts oldest data to stay under the limit. The spike sets `10GB`. This is the cleanest way to bound logs disk on a small SSD. `[verified]`
- Also `-retentionPeriod` (default **7d**) and `-storage.minFreeDiskSpaceBytes`. `[verified]`
- ⚠️ **No native S3/object-storage backend** in stable releases (unlike OpenObserve). NOTE: active dev branches named `heads-object-storage-*` exist in the image registry → object storage is **in development**, not yet released. Don't promise it for a current prod plan. `[verified — saw dev tags; feature not GA]`
- No per-stream retention, no downsampling. `[verified]`

## Resource footprint
- Lean; same `-memory.allowedBytes` caveat as VM (percent is vs HOST RAM — set bytes under a container cap; spike uses `1800MB` under 2 GB). `[verified]`

## Self-metrics
- Prometheus metrics at `/metrics`. `[verified]`

## MCP server (AI tooling)
- **Official, separate from the metrics one:** `github.com/VictoriaMetrics/mcp-victorialogs`. Docker `ghcr.io/victoriametrics/mcp-victorialogs`. `[verified]`
- Env: `VL_INSTANCE_ENTRYPOINT` (e.g. `http://host.docker.internal:9428`), optional `VL_INSTANCE_BEARER_TOKEN`. `[verified]`
- Tools: LogsQL query, stream/field/field-value discovery, query-stats-as-metrics, faceted value analysis, hit counts, `documentation`. Read-only. `[verified]`

## Gotchas checklist
- [ ] Set `VL-Stream-Fields` (or `_stream_fields`) on ingest or everything lands in one default stream.
- [ ] Use `-retention.maxDiskSpaceUsageBytes` to bound SSD use (VL-only superpower).
- [ ] Set `-memory.allowedBytes` under a container cap.
- [ ] It stores logs only — don't point metrics at it.

## Sources
- Releases: https://github.com/VictoriaMetrics/VictoriaLogs/releases
- Docs: https://docs.victoriametrics.com/victorialogs/
- Data ingestion: https://docs.victoriametrics.com/victorialogs/data-ingestion/
- OTLP: https://docs.victoriametrics.com/victorialogs/data-ingestion/opentelemetry/
- Changelog: https://docs.victoriametrics.com/victorialogs/changelog/
- MCP: https://github.com/VictoriaMetrics/mcp-victorialogs
- Grafana datasource: https://docs.victoriametrics.com/victorialogs/integrations/grafana/
