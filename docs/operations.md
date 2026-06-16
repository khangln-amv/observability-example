# Operations — laptop deployment, storage, resources, remote access, tooling

> **Last verified:** 2026-06-16 · **Target host:** Windows 10, i5-9300H (4c/8t), 16 GB RAM, Docker Desktop + WSL2. SSD is space-constrained; **HDD is ruled out** (decision: keep everything on SSD).
> Claim tags: `[verified]` / `[estimate]`.

## 1. Memory — are 1–4 GB caps "too small"? (16 GB host)
**No, not for a low-volume spike — and the key insight: these are CAPS, not reservations.** A container only uses what it needs; idle usage sits far below the cap. So a generous cap costs nothing at idle and just allows bursting. `[verified — Docker memory limits]`

What actually determines "enough" is the **working set** = ingest rate × actively-queried time range × metric/label cardinality. For a personal spike that's small; VictoriaMetrics/Logs genuinely run in a few hundred MB. OpenObserve is the hungry one (caches aggressively). `[verified/estimate]`

Current allocation (bumped up since you have 16 GB — headroom is free):
| Service | Cap | Notes |
|---|---|---|
| OpenObserve | 4 GB | heaviest; `ZO_MEMORY_CACHE_MAX_SIZE=2048` keeps cache inside the cap |
| VictoriaMetrics | 2 GB | `-memory.allowedBytes=1800MB` (percent flag measures HOST RAM, not the cap!) |
| VictoriaLogs | 2 GB | same byte caveat |
| OTel Collector | 768 MB | `memory_limiter` caps at 600 MiB |
| VictoriaTraces (opt) | 1 GB | only with `--profile traces` |
| Grafana (opt) | 1 GB | only with `--profile grafana`; idles ~150 MB |
| cloudflared (opt) | 256 MB | only with `--profile tunnel` |

**Cap WSL2 itself** or it grabs ~50% of host RAM and holds cache. `C:\Users\<you>\.wslconfig`:
```ini
[wsl2]
memory=10GB                # core stack fits here; use 12GB if running grafana+traces+tunnel too
processors=6               # leave 2 threads for Windows
swap=2GB
autoMemoryReclaim=gradual  # hand cached RAM back to Windows
```
Then `wsl --shutdown` and restart Docker Desktop. Under the WSL2 backend, Docker Desktop's Resources sliders are disabled — `.wslconfig` is the real knob. `[verified]`
- Core stack (no optional profiles) sums to ~8.75 GB of caps → fits 10 GB. `[estimate]`
- Full stack (all profiles) → bump WSL to **12 GB** (leaves 4 GB for Windows; close the IDE/heavy browser tabs while testing). `[estimate]`

## 2. SSD-only storage strategy (HDD ruled out)
The data is small at low volume; the risk is **unbounded growth** and **WSL2's disk image never shrinking**. Controls, by component:
- **VictoriaLogs:** true byte cap `-retention.maxDiskSpaceUsageBytes=10GB` (evicts oldest). Tune this to your free space. `[verified]`
- **VictoriaMetrics:** no byte cap — bound via `-retentionPeriod` (lower from 14d if needed) + `-storage.minFreeDiskSpaceBytes=2GB` (read-only guard; halts ingest before the disk fills, does NOT evict). `[verified]`
- **OpenObserve:** keep retention short; OR offload bulk to **R2** (next section) — which is genuinely the best SSD-relief lever here, since OO's data leaves the SSD entirely.
- **Shorten retention across the board** for the comparison phase (7d is plenty to measure compression/ergonomics). Long history is the *real-run* question, not the spike question.

### ⚠️ WSL2 disk image doesn't auto-shrink (the silent SSD eater)
Deleting Docker data (even `docker compose down -v`) frees space *inside* the WSL2 ext4 image, but the backing `.vhdx` on the SSD **stays large**. Reclaim it:
```powershell
# Modern WSL: enable sparse VHD so it auto-returns free space
wsl --manage docker-desktop-data --set-sparse true
# And periodically prune unused Docker objects first:
docker system prune -a --volumes   # (careful: removes stopped containers/unused volumes/images)
```
If sparse isn't available on your WSL build, compact manually via `diskpart` (`select vdisk file="..."; compact vdisk`) after `wsl --shutdown`. `[verified approach; exact path varies by Docker Desktop version — estimate]`
- Find the vhdx: it's under `%LOCALAPPDATA%\Docker\wsl\` (or the Docker Desktop "Disk image location"). `[estimate]`

## 3. OpenObserve on Cloudflare R2 — and the comparison caveat
**Does R2 affect the comparison? YES — it muddies the storage-size measurement.** OO-on-R2 ships compressed Parquet to the cloud; its *local* footprint looks tiny while the real bytes live in R2. VictoriaLogs writes to local disk. So comparing local `du` numbers would be apples-to-oranges. `[verified reasoning]`

**Recommended approach:**
1. **Comparison phase:** both backends on **local disk**, short retention. Measure compression/ergonomics fairly. (R2 block stays commented in compose.)
2. **SSD-relief / longer-run phase:** flip OO to R2 (it's the cleanest way to keep OO off your tight SSD). For a storage comparison in this phase, measure the **R2 bucket size**, not container disk.

R2 config: see `openobserve.md` (env vars), put creds in `.env`, uncomment the `ZO_S3_*` block in `docker-compose.yml`. Single-node + SQLite metadata still works with S3. `[verified]`

## 4. Remote access — Cloudflare Tunnel (free tier)
**Does cloudflared work on the free plan? YES.** Cloudflare Tunnel and Access both work on the free Cloudflare plan — no paid Zero Trust subscription needed. `[verified]`
- Account limits (free): **1,000 tunnels, 500 Access apps**; **Access free tier = 50 users.** Far beyond a personal lab. `[verified]`
- **How many cloudflared instances?** **ONE.** One named tunnel, one `cloudflared` daemon, multiple **ingress/public-hostname** rules — NOT one tunnel per service. `[verified]`
- **Minimal footprint:** expose **one hostname — the OpenObserve UI** — behind **Cloudflare Access** locked to your email. It's the single pane of glass; you rarely need the raw VM/VL UIs remotely. Add more hostnames only on demonstrated need. `[verified/estimate]`

Setup (token / dashboard-managed, the current Docker-recommended way):
1. Zero Trust dashboard → Networks → Tunnels → Create → Cloudflared → Docker → copy the **token**.
2. `.env`: `TUNNEL_TOKEN=eyJhIjoi...`
3. Public Hostnames tab → map `oo.example.com` → `http://openobserve:5080` (compose service name; cloudflared shares the network).
4. `docker compose --profile tunnel up -d`

⚠️ **OTLP over the tunnel:**
- **OTLP/HTTP (:4318)** works over a public hostname (it's HTTPS). If exposed, protect with an Access **service token** (`CF-Access-Client-Id`/`CF-Access-Client-Secret`) or bots will flood it. `[verified]`
- **OTLP/gRPC (:4317) does NOT work over a public hostname** — Cloudflare only supports tunnel gRPC via WARP private-network routing. Keep gRPC LAN/local. `[verified]`
- Watch the **~100 MB request-body limit** on non-Enterprise plans for large OTLP payloads; for high volume prefer a WARP private-network route over a public hostname. `[verified]`
- ToS: the old "HTML-only" §2.8 restriction was **removed Oct 2025**; the remaining media-CDN clause doesn't target Zero-Trust telemetry. Still subject to general acceptable-use terms. `[verified]`

**Do you even need it?** For a single-laptop spike, no — everything is on `localhost`. The tunnel is purely for viewing the UI remotely. `[estimate]`

## 5. Grafana as a neutral viewer (`--profile grafana`)
Why: compare query/dashboard ergonomics on **common ground** instead of each tool's bespoke UI. One Grafana can hold datasources for all backends. `[verified]`
- **VictoriaMetrics** → official `victoriametrics-metrics-datasource` plugin (MetricsQL) — auto-installed. `[verified]`
- **VictoriaLogs** → official `victoriametrics-logs-datasource` plugin (LogsQL) — auto-installed. `[verified]`
- **VictoriaTraces** → built-in **Jaeger** datasource (`/select/jaeger`, stable) AND an experimental **Tempo** datasource (`/select/tempo`). Needs `--profile traces`. `[verified]`
- **Grafana Tempo** → native **Tempo** datasource (`http://tempo:3200`). Needs `--profile traces`. `[verified]`

### Switching between trace backends (VictoriaTraces vs Tempo)
Three trace datasources are auto-provisioned: **Tempo** (type `tempo`), **VictoriaTraces (Jaeger)** (type `jaeger`), **VictoriaTraces (Tempo)** (type `tempo`, experimental). Two ways to switch:
- **Explore datasource picker** — switches across ANY datasource types. Always reliable; the recommended way to A/B. `[verified]`
- **Dashboard "Datasource" variable** — filters by a SINGLE plugin type. A variable of type `tempo` lists **Tempo + VictoriaTraces (Tempo)** in one dropdown → true single-dropdown switch. The Jaeger entry won't appear there (different type). So: for the dashboard-variable switch, compare via the two `tempo`-type sources; if VictoriaTraces' experimental Tempo/TraceQL support misbehaves, fall back to its Jaeger datasource in Explore. `[verified]`
- Collector must be fanning traces to both (uncomment the 3-way trace pipeline in `config.yaml` — see README "Trace A/B"). Tempo here is monolithic on LOCAL disk (`tempo/tempo.yaml`); for the real storage-cost story Tempo's advantage is object storage, not local disk. `[verified]`
- **OpenObserve metrics** → via its Prometheus-compatible endpoint `/api/<org>/prometheus` (built-in Prometheus datasource, basic auth). `[verified]`
- ⚠️ **OpenObserve logs & traces have no clean Grafana datasource** — its Grafana plugin is **unsigned** (needs `allow_loading_unsigned_plugins` + download from OO's release URL), and there's no Loki/Tempo-compatible read path. So evaluate **OO logs/traces in OpenObserve's own UI**. This asymmetry is expected; don't fight it. `[verified]`

Datasources are auto-provisioned from `../grafana/provisioning/datasources/datasources.yaml`. Grafana at `http://localhost:3000` (admin/admin — change it). Idles ~150 MB; 1 GB cap is comfortable. `[verified/estimate]`

## 6. MCP servers (AI assistant access)
Configured in `../.mcp.json`. They let an AI assistant query the data and manage containers. `claude mcp list` to confirm.
| Server | Reaches | Status |
|---|---|---|
| victoriametrics | `host.docker.internal:8428` | official, free |
| victorialogs | `host.docker.internal:9428` | official, free |
| docker | local Docker socket | community, via `uvx` |
- VictoriaTraces has an official MCP too (`mcp-victoriatraces`) — add it when running `--profile traces`. `[verified]`
- **OpenObserve's MCP is Enterprise-only**; OSS fallback is community `mdfranz/openobserve-oss-mcp`. `[verified]`
- `host.docker.internal` lets the MCP containers reach the published ports on Docker Desktop (Mac+Windows). If the AI runs on a **different machine** than the stack, point these at the host's LAN IP or the Cloudflare hostname. `[verified]`

## Sources
- WSL config: https://learn.microsoft.com/en-us/windows/wsl/wsl-config
- WSL disk / sparse VHD: https://learn.microsoft.com/en-us/windows/wsl/disk-space
- CF Tunnel: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/
- CF account limits: https://developers.cloudflare.com/cloudflare-one/account-limits/
- CF Zero Trust plans (50 users): https://www.cloudflare.com/plans/zero-trust-services/
- CF gRPC limitation: https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/use-cases/grpc/
- CF ToS update: https://blog.cloudflare.com/updated-tos/
- Grafana VL datasource: https://docs.victoriametrics.com/victorialogs/integrations/grafana/
- OO Grafana plugin: https://openobserve.ai/docs/administration/maintenance/operator-guide/openobserve-plugin-for-grafana/
