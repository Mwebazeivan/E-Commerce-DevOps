# Kijani Market DevOps Lab

Kijani Market is a small online retailer that needs a repeatable, secure way to
deploy its product catalogue and order service. This lab implements a live web
dashboard with customer self-registration and login, a standard-library Python
API, a least-privilege Linux service, a hardened container image, and a
Kubernetes Deployment/Service with a persistent account database.

Customer passwords are stored as PBKDF2-SHA256 hashes, and authentication uses
random, server-side sessions in SQLite with an HttpOnly, SameSite cookie.
Accounts persist across service restarts when the configured database path is
persistent. Inventory and sample orders remain in process memory and reset on
restart. This is a coursework demo, not a production payment service.

## Architecture and network plan

```text
Administrator workstation
        | HTTPS/SSH in a real deployment; HTTP only for this local lab
        v
Linux host / Kubernetes node (example lab subnet: 192.168.56.0/24)
        |
        +-- Docker container: non-root API, TCP 8080
        |
        +-- Kubernetes Service: ClusterIP TCP 80
                |
                +-- Deployment: 1 API Pod, TCP 8080
                      |
                      +-- PersistentVolumeClaim: SQLite accounts and sessions
```

| Component | Example address / port | Purpose |
|---|---|---|
| Admin workstation | `192.168.56.10/24` | Proposed management client in an isolated VM lab |
| Linux node | `192.168.56.20/24` | Proposed host address in an isolated VM lab |
| Current WSL2 Linux interface | `172.18.96.237/20` | Dynamically assigned address observed during validation |
| Current WSL2 default gateway | `172.18.96.1` | Dynamically assigned route observed during validation |
| API process/container | TCP `8080` | HTTP health and store API |
| Kubernetes Service | ClusterIP, TCP `80` | Stable in-cluster endpoint |
| Kubernetes Pod network | `10.244.0.0/16` (cluster-dependent) | Pod-to-pod traffic |
| Kubernetes Service network | `10.96.0.0/12` (cluster-dependent) | Virtual service addresses |

These are a proposed isolated lab plan, not addresses configured on the
workstation. In the current WSL2 environment, the Linux hostname is `INGABO`;
the `eth0` address and gateway above are managed by WSL and can change. I did
not replace that dynamic configuration. Use the actual VM/cluster address
ranges if they differ; do not apply the proposed subnet to an organisation's
production network.

## API endpoints

* `GET /`: responsive Kijani Market operations dashboard.
* `GET /healthz`, `GET /readyz`: public liveness and database-readiness checks.
* `POST /api/auth/register`: create a customer account and sign in.
* `POST /api/auth/login`, `POST /api/auth/logout`: manage the customer session.
* `GET /api/auth/me`: return the signed-in customer.
* `GET /api/products`, `GET /api/orders`: authenticated sample data.
* `POST /api/orders`: authenticated order request, e.g.
  `{"product_id":"coffee","quantity":2}`.

## Local checks

Requires Python 3.10+; the API itself uses only the Python standard library.

```bash
python3 -m unittest discover -s tests -v
python3 app/main.py
```

Open the dashboard at <http://localhost:8080/>, choose **Create account**, and
register a username and password (12–128 characters). The app checks service
health, shows live sample stock and orders, and lets signed-in customers place
a test order. Local HTTP is used only for the lab; set `COOKIE_SECURE=true`
when serving the app over HTTPS.

```powershell
curl.exe http://127.0.0.1:8080/healthz
```

## Linux host administration

On an Ubuntu/Debian lab VM, copy/clone this project and run
`sudo bash scripts/provision-linux.sh`. The script creates a locked-down
`ecomsvc` system account and `ecom-app` group, installs the service code under
`/opt/kijani-store` (including the dashboard assets), stores the SQLite database
under `/var/lib/kijani-store`, configures a systemd unit, and enables the
service. Check it with:

```bash
id ecomsvc
stat -c '%A %U:%G %n' /opt/kijani-store /opt/kijani-store/app/main.py
systemctl --no-pager status kijani-store
sudo bash scripts/network-check.sh 127.0.0.1 8080
```

The provisioning script changes the Linux host and must only be run with
administrator approval on a disposable/authorized lab VM.

## Docker and Kubernetes

The published image is available at [mwebazeivan/kijani-store on Docker Hub](https://hub.docker.com/r/mwebazeivan/kijani-store):

```bash
docker pull mwebazeivan/kijani-store:1.2.0
docker volume create kijani-store-data
docker run --rm -d --name kijani-store -p 8080:8080 \
  -v kijani-store-data:/data mwebazeivan/kijani-store:1.2.0
```

To build the image from source instead:

```bash
docker build -t kijani-store:1.2.0 .
docker volume create kijani-store-data
docker run --rm -d --name kijani-store -p 8080:8080 \
  -v kijani-store-data:/data kijani-store:1.2.0
docker ps
docker inspect --format '{{.State.Health.Status}}' kijani-store
docker logs kijani-store
```

Create and enable Docker Desktop Kubernetes from Docker Desktop's Kubernetes
page, then select that context and deploy the public image:

```bash
kubectl config use-context docker-desktop
kubectl cluster-info
kubectl apply -f k8s/
kubectl rollout status deployment/kijani-store
kubectl get pvc,deployments,pods,services -l app=kijani-store
kubectl port-forward service/kijani-store 8081:80
```

Then open <http://localhost:8081/>. The Kubernetes deployment uses one API
replica because SQLite is stored on a single-writer persistent volume; running
multiple replicas with independent local databases would split customer
accounts and sessions. The cluster can be scaled for a stateless exercise, but
use a shared database such as PostgreSQL before running multiple API replicas.

The Deployment sets a non-root identity, read-only root filesystem, dropped
Linux capabilities, resource requests/limits, HTTP probes, and a persistent
volume claim for accounts and sessions. The ConfigMap contains non-secret
runtime settings. No credentials or payment secrets belong in this repository.

## Evidence captures

The `evidence/` directory contains genuine browser captures of the host health
endpoint and the deployed Kubernetes health and product endpoints, plus
numbered terminal captures of Linux service administration, networking, Git,
Docker, Kubernetes rollout/scaling, and API test results. Capture fresh
screenshots of the sign-up/login flow and Docker Desktop Kubernetes after
enabling the cluster; old screenshots show the earlier API-only version.
