# OpenTelemetry Collector — the fan-out hub

> **Last verified:** 2026-06-16 · **Describes version:** contrib 0.154.0 · **Role:** receives telemetry once, fans **identical** data to every backend so comparisons are apples-to-apples.
> Config file: `../config.yaml` (mounted read-only into the container).

## Why a collector at all
It's the single control point. Apps emit OTLP **once** to the collector; the collector duplicates each signal to multiple backends. That's what makes the comparison fair (both backends get byte-identical data) and is also where **PII redaction** belongs (strip once, before anything leaves). `[design]`

## Image / pinning
- `otel/opentelemetry-collector-contrib:0.154.0`. **Contrib** (not core) is required — it carries the `prometheusremotewrite` exporter and the `prometheus` receiver used here. `[verified — pulled & validated]`

## Data flow in this repo
```
apps/tools ──OTLP──▶ collector ─┬─ logs    ─▶ OpenObserve + VictoriaLogs
                                ├─ metrics ─▶ OpenObserve + VictoriaMetrics
                                └─ traces  ─▶ OpenObserve  (+ VictoriaTraces if --profile traces)
                  collector also SCRAPES each backend's /metrics ─▶ both metric stores (cross-monitoring)
```

## Endpoints it exposes / targets (all `[verified]`)
| Direction | Endpoint |
|---|---|
| Receive OTLP/gRPC | `0.0.0.0:4317` |
| Receive OTLP/HTTP | `0.0.0.0:4318` |
| → OpenObserve | `http://openobserve:5080/api/default` (+ Basic auth) |
| → VictoriaLogs | `http://victorialogs:9428/insert/opentelemetry/v1/logs` |
| → VictoriaMetrics | `http://victoriametrics:8428/api/v1/write` (Prom remote-write) |
| → VictoriaTraces (opt) | `http://victoriatraces:10428/insert/opentelemetry/v1/traces` |
| Collector self-metrics | `:8888/metrics` |

## ⚠️ Version-volatile gotcha that bit this setup
`service.telemetry.metrics.address` was **removed** in current collector releases. Using it now fails at startup:
> `'service.telemetry.metrics' ... has invalid keys: address`

The replacement is the SDK `readers` schema:
```yaml
service:
  telemetry:
    metrics:
      readers:
        - pull:
            exporter:
              prometheus:
                host: 0.0.0.0
                port: 8888
```
`[verified — caught by `otelcol validate` against 0.154.0]`. **Always run `otelcol validate` after editing config** (see below).

## Other config notes
- `memory_limiter` processor is **first** in every pipeline — caps RAM so a telemetry burst can't OOM the collector. Sized to the container limit (600 MiB under a 768 MB cap). `[verified pattern]`
- `VL-Stream-Fields` header on the VictoriaLogs exporter keeps logs in meaningful streams. `[verified]`
- PII redaction: an `attributes/redact` processor is stubbed (commented) — insert it between `memory_limiter` and `batch` in the pipelines. `[design]`
- VM uses Prometheus remote-write (most battle-tested); native OTLP at `/opentelemetry/v1/metrics` is the alternative if you want OTLP on both sides.

## How to validate config before `up` (do this every edit)
```bash
docker run --rm -v "$PWD/config.yaml:/etc/otel/config.yaml:ro" \
  otel/opentelemetry-collector-contrib:0.154.0 validate --config=/etc/otel/config.yaml
# empty output + exit 0 = valid
```

## Sources
- Releases: https://github.com/open-telemetry/opentelemetry-collector-releases/releases
- Telemetry `readers` config: https://opentelemetry.io/docs/collector/internal-telemetry/
- Exporters: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter
