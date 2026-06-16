# OpenObserve — stack reference

> **Last verified:** 2026-06-16 · **Describes version:** v0.90.3 (OSS) · **Role:** all-in-one logs + metrics + traces backend, the "single binary" side of the comparison.
> Claim tags: `[verified]` = official docs/registry checked on the date above · `[vendor]` = vendor's own claim · `[estimate]` = engineering judgment. Re-verify anything older than ~3 months; OpenObserve ships fast.

## What it is
A single Go/Rust binary that stores and queries **logs, metrics, AND traces** with a built-in UI, SQL query language, dashboards, alerting, pipelines (VRL), and RUM. It is the "one tool does everything" contender against the multi-component Victoria stack. `[verified]`

## Image / pinning
- OSS image: `public.ecr.aws/zinclabs/openobserve:v0.90.3` — the `zinclabs` ECR namespace is **still correct** as of 2026-06. `[verified — image manifest pulled]`
- Latest is the v0.90.x patch line (v0.91.0 exists only as `-rc` prereleases). `[verified]`
- ⚠️ The **Enterprise** image moved to a different registry: `o2cr.ai/openobserve/openobserve-enterprise`. That is NOT the OSS image — stay on `zinclabs/openobserve` for the OSS build. `[verified]`
- Always pin a version; `:latest` drifts.

## Ingestion (from the OTel Collector, `otlphttp` exporter)
- **Base endpoint:** `http://<host>:5080/api/<org>` — for the default org, `http://openobserve:5080/api/default`. The collector appends `/v1/logs`, `/v1/metrics`, `/v1/traces` itself, so one base endpoint serves all three signals. `[verified]`
- Default org name is `default`. `[verified]`
- ⚠️ **No trailing slash** on the endpoint — a trailing `/` makes the collector build `…/api/default//v1/logs` → **404**. `[verified]`
- **Auth:** HTTP Basic, header `Authorization: Basic <base64(email:password)>`. Generate with `echo -n 'email:password' | base64`. Token-based auth also works; Basic is the documented OSS default. `[verified]`

## Query
- **SQL** over logs/metrics/traces, plus PromQL for metrics and VRL for transforms. `[verified]`
- Built-in web UI at `:5080`. Recent additions: visual SQL query builder, SQL auto-complete, NL field-value search, AI assistant (NLP→SQL/PromQL/VRL), service graph for traces. `[verified]`

## Storage
- Default: local disk at `ZO_DATA_DIR` (`/data`). Metadata in embedded **SQLite** in local/single-node mode (Postgres only for cluster). `[verified]`
- **Object storage (S3 / Cloudflare R2)** is supported in single-node local mode — data segments (Parquet) go to the bucket, SQLite metadata stays local. Env vars:
  | Var | Value for R2 |
  |---|---|
  | `ZO_LOCAL_MODE` | `true` |
  | `ZO_LOCAL_MODE_STORAGE` | `s3` (the toggle) |
  | `ZO_S3_PROVIDER` | `s3` (R2 is S3-compatible; no dedicated R2 provider) |
  | `ZO_S3_SERVER_URL` | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` (account URL, **not** bucket host) |
  | `ZO_S3_REGION_NAME` | `auto` |
  | `ZO_S3_BUCKET_NAME` | your bucket |
  | `ZO_S3_ACCESS_KEY` / `ZO_S3_SECRET_KEY` | R2 API token pair |
  | `ZO_S3_FEATURE_FORCE_HOSTED_STYLE` | `false` (R2 needs path-style; this is the documented OO var) |
  `[verified]`
- R2 gotchas: region `auto`; keep path-style; if HTTP/2 handshake errors appear, try `ZO_S3_FEATURE_HTTP1_ONLY=true`. R2 isn't on OO's officially-listed providers (aws/minio/gcs/oss/azure) so treat as generic-S3 and verify empirically. `[verified for vars; R2 specifics estimate]`
- **Comparison impact:** running OO on R2 makes its *local* footprint tiny (bulk lives in R2) — see `comparison.md` and `operations.md` before using R2 in a storage-size test.

## Resource footprint
- Docs **recommend ≥8 GB** for single-node; OO grabs ~50% of available RAM for query cache by default. `[verified]`
- Cap the cache to respect a container memory limit: `ZO_MEMORY_CACHE_MAX_SIZE` (value in **MB**). `[verified]`
- In this spike it runs under a 4 GB cap at low ingest, but it is **the heaviest of the four components** — a real finding, not a misconfiguration. `[estimate]`

## Self-metrics (for cross-monitoring)
- Prometheus metrics at `/metrics`, **but off by default** — set `ZO_PROMETHEUS_ENABLED=true` or the scrape silently fails. `[verified]`
- Metrics carry `cluster`/`instance` labels (`ZO_CLUSTER_NAME` / `ZO_INSTANCE_NAME`). `[verified]`

## MCP server (AI tooling)
- Official built-in MCP server exists **but is Enterprise-only** (remote Streamable HTTP at `/api/<org>/mcp`, Basic auth, 100+ tools). **Not available on the OSS image.** `[verified]`
- OSS fallback: community `github.com/mdfranz/openobserve-oss-mcp` (read-only SQL, Python/`uv`, thin docs). `[verified exists]`
- Fairness note: Victoria components ship free official MCP servers; OpenObserve's is paid-tier. See `operations.md`.

## Notable recent features (≤6 months)
AI assistant + LLM observability (trace/DAG view for AI workloads); service catalog / service graph for traces (v0.90); dashboard panel-level time ranges + variables + iframe embedding; visual SQL builder; alerting Activity tab. `[verified]`

## Gotchas checklist
- [ ] Pin the version (not `:latest`).
- [ ] `ZO_PROMETHEUS_ENABLED=true` if you scrape `/metrics`.
- [ ] No trailing slash on the OTLP endpoint.
- [ ] Cap `ZO_MEMORY_CACHE_MAX_SIZE` when imposing a container memory limit.
- [ ] On R2: account-URL endpoint, region `auto`, path-style.

## Sources
- Releases: https://github.com/openobserve/openobserve/releases
- ECR: https://gallery.ecr.aws/zinclabs/openobserve
- Getting started: https://openobserve.ai/docs/getting-started/
- OTLP ingestion: https://openobserve.ai/docs/ingestion/logs/otlp/
- Env vars: https://openobserve.ai/docs/environment-variables/
- Storage mgmt: https://openobserve.ai/docs/administration/maintenance/storage-management/storage/
- Expose metrics: https://openobserve.ai/docs/expose-metrics/
- Performance/RAM: https://openobserve.ai/docs/performance/  ·  https://github.com/openobserve/openobserve/discussions/2711
- MCP: https://openobserve.ai/docs/integration/mcp/
