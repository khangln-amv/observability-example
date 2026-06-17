# Observability spike — OpenObserve vs Victoria, side by side

A "see it in action" setup. One OTel Collector receives your internal tools'
telemetry and fans **identical** data to both OpenObserve and the Victoria stack
(VictoriaMetrics + VictoriaLogs, + optional VictoriaTraces), so you can compare
them on YOUR real data. They also cross-monitor each other.

> 📚 **Full knowledge base in [`docs/`](docs/README.md)** — per-stack references
> (versions, endpoints, flags, gotchas), the [head-to-head comparison](docs/comparison.md),
> and [operations](docs/operations.md) (RAM, SSD, R2, Cloudflare, Grafana, MCP).
> Written to be picked up by any future session/model/teammate. **This README is
> the quick-start; `docs/` is the durable record.**

> **Audited & corrected 2026-06** against current docs/registries. Highlights:
> fixed a **breaking config-path bug**; **pinned all images** to verified tags;
> added `ZO_PROMETHEUS_ENABLED` (cross-monitoring was silently broken); migrated the
> collector's removed `telemetry.metrics.address` to the new `readers` schema
> (caught by `otelcol validate`); tuned RAM + disk guards; added `.mcp.json`,
> Grafana + VictoriaTraces + Cloudflare-tunnel **opt-in profiles**. Full rationale
> in `docs/`.

---

## 1. Run it

```bash
cd observability
docker compose up -d                     # core stack (OO + VM + VL + collector)
docker compose logs -f otel-collector    # watch data arrive (debug exporter)
```

Optional opt-in profiles (combine as needed):
```bash
docker compose --profile grafana up -d   # neutral viewer at :3000 (admin/admin)
docker compose --profile traces  up -d   # VictoriaTraces (:10428) + Tempo (:3200) for the trace A/B
docker compose --profile tunnel  up -d   # Cloudflare tunnel (needs TUNNEL_TOKEN in .env)
```

UIs:
- OpenObserve:     http://localhost:5080  (admin@example.com / ChangeMe123!)
- VictoriaLogs:    http://localhost:9428/select/vmui
- VictoriaMetrics: http://localhost:8428/vmui
- Grafana (opt):   http://localhost:3000  ·  VictoriaTraces (opt): http://localhost:10428/select/vmui  ·  Tempo API (opt): http://localhost:3200

### Trace A/B — fan out to OpenObserve + VictoriaTraces + Tempo
The collector can send each trace to all three at once so you compare them on identical spans:
1. In `config.yaml`, uncomment the `otlphttp/victoriatraces` and `otlp/tempo` exporters and swap the
   `traces` pipeline to the 3-way `exporters:` line (both are marked inline).
2. `docker compose --profile grafana --profile traces up -d`
3. In **Grafana → Explore**, use the datasource picker to switch between **Tempo**, **VictoriaTraces
   (Jaeger)**, and **VictoriaTraces (Tempo)** and run the same query against each. For a single-dropdown
   switch inside a dashboard, add a **Datasource variable of type `tempo`** — it lists both Tempo and
   VictoriaTraces (Tempo) together (see `docs/operations.md`). OpenObserve traces stay in OO's own UI.

Point your internal tools' OTLP exporters at:
- gRPC: `localhost:4317`   HTTP: `localhost:4318`

Stop / wipe:
```bash
docker compose down              # stop, keep data
docker compose down -v           # stop AND delete all stored telemetry (fresh start)
```

## 2. Test the pipeline end-to-end

Confirm the fan-out works **before** wiring in real tools. Two ways:

**a) Zero-dependency Python emitter** (sends OTLP/HTTP logs to :4318):
```bash
python3 test_emit.py --count 50 --message "hello from the spike"
```

**b) The OTel project's load generator** (logs / metrics / traces), via the overlay:
```bash
docker compose -f docker-compose.yml -f docker-compose.testgen.yml run --rm gen-logs
docker compose -f docker-compose.yml -f docker-compose.testgen.yml run --rm gen-metrics
docker compose -f docker-compose.yml -f docker-compose.testgen.yml run --rm gen-traces
```

Then verify the SAME data landed in BOTH backends:
- **OpenObserve** (http://localhost:5080) → Logs / Metrics / Traces
- **VictoriaLogs** (http://localhost:9428/select/vmui) → run `*` or `service.name:"spike-test-emitter"`
- **VictoriaMetrics** (http://localhost:8428/vmui) → query a metric name

Seeing logs in **both** OpenObserve and VictoriaLogs = the collector fan-out is working.
Cross-monitoring check: in VictoriaMetrics, query `up` — you should see series for
the `openobserve`, `victorialogs`, `victoriametrics`, and `otel-collector-self` jobs.

## 3. Let me (Claude) query the stack — MCP servers

`.mcp.json` in this repo wires up three MCP servers so I can read your data and
manage the containers directly. Run `claude mcp list` after starting Claude here.

| Server | What it gives me | Source |
|---|---|---|
| **victoriametrics** | MetricsQL/PromQL queries, cardinality/TSDB debug, embedded VM docs | official `VictoriaMetrics-Community/mcp-victoriametrics` |
| **victorialogs** | LogsQL queries, stream/field discovery, embedded VL docs | official `VictoriaMetrics/mcp-victorialogs` |
| **docker** | bring services up/down, tail logs, `docker stats` | community `ckreiling/mcp-server-docker` (via `uvx`) |

Notes:
- The VM/VL servers run as Docker containers and reach the stack via
  `host.docker.internal` (works on Docker Desktop). They need the `docker` CLI
  and `uvx` available where Claude Code runs.
- **OpenObserve's own MCP server is Enterprise-only** — not available on the OSS
  image used here. That asymmetry (free official MCP for Victoria, paid for OO) is
  itself a fair-comparison data point. If you want it on OSS, the community
  `mdfranz/openobserve-oss-mcp` is the fallback.
- If Claude Code runs on a **different machine** than the stack, edit the endpoints
  in `.mcp.json` to the host's LAN IP or your Cloudflare hostname.

## 4. Resource limits — is 1–4 GB per service too small? (16 GB host)

**No, not for a low-volume spike — and the key point: these are CAPS, not
reservations.** A container only uses what it needs; idle sits far below the cap.
A generous cap costs nothing at idle and just allows bursting. Since you have 16 GB,
the caps are set generously (full reasoning + the working-set math in
[`docs/operations.md`](docs/operations.md)).

**Cap WSL2 globally** or it grabs ~50% of RAM and holds cache. `C:\Users\<you>\.wslconfig`:
```ini
[wsl2]
memory=10GB                # core stack fits here; use 12GB if also running grafana+traces+tunnel
processors=6               # leave 2 threads for Windows
swap=2GB
autoMemoryReclaim=gradual  # hand cached RAM back to Windows
```
Then `wsl --shutdown` and restart Docker Desktop. (Under WSL2, Docker Desktop's
Resources sliders are disabled — `.wslconfig` is the real knob.)

Per-container caps in the compose file:

| Service | Cap | Rationale |
|---|---|---|
| OpenObserve | **4 GB** | Heaviest; docs recommend 8 GB, grabs ~50% RAM for cache → `ZO_MEMORY_CACHE_MAX_SIZE=2048` (MB) keeps it inside the cap and gives query headroom. |
| VictoriaMetrics | 2 GB | Lean; `-memory.allowedBytes=1800MB` (its `-memory.allowedPercent` measures **host** RAM, not the container cap). |
| VictoriaLogs | 2 GB | Same engine family, same treatment. |
| OTel Collector | 768 MB | Stateless; `memory_limiter` caps it at 600 MiB. |
| VictoriaTraces (opt) | 1 GB | only with `--profile traces`. |
| Grafana (opt) | 1 GB | only with `--profile grafana`; idles ~150 MB. |
| cloudflared (opt) | 256 MB | only with `--profile tunnel`. |

Core stack ≈ 8.75 GB of caps → fits a 10 GB WSL VM. All profiles → use 12 GB.

> The asymmetric RAM (4 GB OO vs 2 GB each Victoria) reflects reality, not bias —
> OO is the heavier single binary. For an *equal-budget* comparison, set them equal
> and watch which copes better (`docker stats`).

Disk guards: `-storage.minFreeDiskSpaceBytes=2GB` (both Victoria services, read-only
before the disk fills), and `-retention.maxDiskSpaceUsageBytes=10GB` on VictoriaLogs
(a true byte cap — VL-only; single-node VictoriaMetrics has no byte cap, only time
retention).

## 5. Storage — SSD-only (HDD ruled out)

You're keeping everything on the SSD. The data is small at low volume; the real
risks are **unbounded growth** and **WSL2's disk image never shrinking**. Full
playbook in [`docs/operations.md`](docs/operations.md); the essentials:

- **Bound each backend's disk:** VictoriaLogs `-retention.maxDiskSpaceUsageBytes`
  (evicts oldest — tune to your free space); VictoriaMetrics via `-retentionPeriod`
  + `-storage.minFreeDiskSpaceBytes` (halts ingest, doesn't evict); OpenObserve via
  short retention **or** offload to R2 (below). **Shorten retention to ~7d for the
  comparison phase** — long history is the real-run question, not the spike's.
- ⚠️ **WSL2's `.vhdx` doesn't auto-shrink.** Even `docker compose down -v` frees
  space *inside* the image but not on the SSD. Reclaim it:
  ```powershell
  wsl --manage docker-desktop-data --set-sparse true   # auto-return free space
  docker system prune -a --volumes                      # prune first (destructive)
  ```
  (If sparse isn't supported on your build, `diskpart` → `compact vdisk` after
  `wsl --shutdown`.)

**OpenObserve on R2 — and does it affect the comparison?** **Yes, it muddies the
storage-size measurement:** OO-on-R2 ships compressed Parquet to the cloud, so its
*local* footprint looks tiny while the real bytes live in R2 (you'd measure the R2
bucket, not `du`), plus R2 adds query latency. So:
- **Comparison phase:** both backends on **local disk**, short retention — fair.
- **SSD-relief / longer-run phase:** R2 is genuinely the **best way to keep OO off
  your tight SSD**. Flip it on then (fill R2 creds in `.env`, uncomment the `ZO_S3_*`
  block in `docker-compose.yml`). R2 gotchas: account-URL endpoint, region `auto`,
  path-style. OO stays single-node (SQLite metadata) with S3. See `docs/openobserve.md`.

## 6. Remote access — Cloudflare Tunnel (cloudflared)

**Does it work on the free Cloudflare plan? Yes.** Cloudflare Tunnel *and* Access
both run on the free plan — no paid Zero Trust subscription. Free limits: 1,000
tunnels, 500 Access apps, **50 Access users** — far beyond a personal lab.

**How many tunnels/instances?** **One.** One named tunnel, one `cloudflared`
daemon, multiple ingress rules. You do *not* need one per service.

**Recommended approach (token / dashboard-managed):**
1. Cloudflare Zero Trust dashboard → Networks → Tunnels → **Create a tunnel** →
   Cloudflared → name it `obs-spike` → choose **Docker** and copy the **token**.
2. Put it in `.env` as `TUNNEL_TOKEN=eyJhIjoi...`.
3. In the tunnel's **Public Hostnames** tab, add hostnames pointing at the compose
   **service names** (cloudflared shares the network):
   - `oo.example.com`  → `http://openobserve:5080`
   - (optionally) `vm.example.com` → `http://victoriametrics:8428`
   - (optionally) `vl.example.com` → `http://victorialogs:9428`
4. Start it: `docker compose --profile tunnel up -d`

**How many hostnames do you actually need?** For "see how it functions remotely",
**just one: the OpenObserve UI.** It's your single pane of glass and can query
everything in the system. Add the VM/VL native UIs only if you find you want them.

**Secure it:** put that hostname behind **Cloudflare Access** locked to your own
email — a Cloudflare login in front of the UI, far safer than exposing OO's auth raw.

**OTLP ingest over the tunnel?**
- **OTLP/HTTP (:4318)** works over a public hostname (it's just HTTPS). If you
  expose it, protect it with an Access **service token** (sender adds
  `CF-Access-Client-Id` / `CF-Access-Client-Secret`) — an open ingest endpoint
  will get spammed and balloon your storage.
- **OTLP/gRPC (:4317) does NOT work over a public hostname** — Cloudflare only
  supports tunnel gRPC via WARP private-network routing. Keep gRPC local/LAN.

**Do you even need the tunnel?** No — for a single-laptop spike everything is
reachable at `localhost`. The tunnel is purely for viewing the UI when you're away
from the laptop. Minimal footprint: **1 Access-protected hostname (OpenObserve).**

## 7. What to actually measure (the point of the exercise)

- **Disk / compression on identical data** — the honest version of the "40%
  smaller" claims, on YOUR logs:
  ```bash
  docker system df -v        # per-volume usage
  ```
  Let it run a few days, then compare `oo-data` vs `vl-data` for the same ingested
  logs. (Keep both on local disk for this — see Storage.)
- **Resource use**, side by side, live: `docker stats`.
- **Query ergonomics** — ask the SAME real questions in both: OpenObserve = SQL,
  VictoriaLogs = LogsQL. Try "all errors in the last hour from service X", "count
  by level over time", a full-text search. This is the thing reading can't teach.
- **UI/UX feel** — live tail, dashboards, alert setup. Which does your team want
  to look at every day?
- **AI/tooling** — VM/VL ship free official MCP servers; OO's is Enterprise-only.

### Measuring your real daily volume
After ~3 days: stored size ÷ days = stored/day; × target retention = disk for a
longer run. Tells you immediately whether a laptop suffices for the real 6-month run.

## Notes / scope

- This is a **learning spike**, not production. Retention short, one host, minimal auth.
- Cross-monitoring here is **mutual**, not external: if the laptop sleeps/reboots,
  both go down together and neither records it. A real run wants one independent
  external heartbeat (dead-man's switch).
- **Toggle cross-monitoring:** in `config.yaml`, the `metrics` pipeline `receivers:`
  line controls it — `[otlp, prometheus/self]` = ON, `[otlp]` = OFF. Keep it ON for
  backend health visibility; turn it OFF (or just scope your queries by
  `service.name`) when measuring your app's storage / R2 ops / compression, since the
  backends' own metrics otherwise inflate those numbers — worst at low volume,
  negligible once real app data dominates.
- **Traces:** default to OpenObserve only. VictoriaTraces now exists (`--profile
  traces`) but is **pre-1.0 / "work in progress"** — fine to demo, not a safe
  long-term store yet. See [`docs/victoriatraces.md`](docs/victoriatraces.md).
- **Grafana** (`--profile grafana`) gives a neutral pane over VM/VL/VictoriaTraces +
  OO-metrics; OO logs/traces stay in OO's own UI. See `docs/operations.md`.
- **New since the first draft, worth a look:** VictoriaLogs added a Splunk ingest
  protocol, CSV export, and stream-field sidebar filtering; VictoriaMetrics added
  native-histogram ingestion (downsampling is still Enterprise-only). OpenObserve
  added a service graph for traces, a visual SQL query builder, and AI/LLM
  observability. Don't expect downsampling or native object-storage from the
  Victoria components — neither exists in the OSS single-node builds.
