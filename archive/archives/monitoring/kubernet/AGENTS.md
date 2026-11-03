## Grafana Dashboard Management

### GitOps Workflow
- All dashboards are provisioned via ConfigMaps + ArgoCD (not via Grafana UI)
- Dashboards live in `/var/lib/grafana/dashboards/gitops/` mounted from ConfigMaps
- Provider config in `grafana-dashboard-provider.yaml`: `updateIntervalSeconds: 30`, `disableDeletion: true`, `editable: false`
- ConfigMaps are listed in `kustomization.yaml` and their volumes/mounts are in `grafana.yaml`

### Adding a new dashboard
1. Export the dashboard JSON from Grafana API or UI
2. Clean the JSON (set `"id": null`, remove any auto-generated `"id"` fields)
3. Create a ConfigMap YAML file: `grafana-dashboard-<name>.yaml`
4. Add volume + volumeMount in `grafana.yaml`
5. Add to `kustomization.yaml`
6. Commit and push → ArgoCD syncs automatically

### Active Dashboards
| Title | File | UID |
|-------|------|-----|
| Uptime - Services | `grafana-dashboard-uptime.yaml` | `uptime-services` |
| Uptime - Services (Dynamique) | `grafana-dashboard-uptime-dynamic.yaml` | `uptime-services-dynamic` |
| Uptime - Services (Laurent) | `grafana-dashboard-uptime-laurent.yaml` | `uptime-laurent` |
| Docker and system monitoring | `grafana-dashboard-docker.yaml` | `5f76f2c9-...` |
| Kubernetes cluster monitoring | `grafana-dashboard-k8s.yaml` | `67d460b1-...` |
| Node Exporter Full | `grafana-dashboard-node-full.yaml` | `rYdddlPWk` |

### Dashboard UIDs in ConfigMaps
Each ConfigMap has its dashboard JSON as a single data key with a `.json` suffix (e.g. `uptime-services-dynamique.json`). The UID inside the JSON must be stable — it's what Grafana uses to identify the dashboard. The provisioned dashboard UID takes precedence over any existing database entry with the same UID.
