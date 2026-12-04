# Kijani Market DevOps Lab

Kijani Market is a small online retailer that needs a repeatable, secure way to
deploy its product catalogue and order service. This lab implements a
standard-library Python API, a least-privilege Linux service, a hardened
container image, and a Kubernetes Deployment/Service with externalized
configuration and health probes.

The API is a teaching/demo service: its product inventory and orders are held
in process memory and reset on restart. It is not intended for real customer
or payment data.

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
                +-- Deployment: 2 API Pods by default, TCP 8080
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

* `GET /healthz`, `GET /readyz`: health and readiness checks.
* `GET /api/products`: list products and remaining stock.
* `POST /api/orders`: submit `{"product_id":"coffee","quantity":2}`.
* `GET /api/orders`: list orders created since this process started.

## Local checks

Requires Python 3.10+; the API itself uses only the Python standard library.

```powershell
python -m unittest discover -s tests -v
python app\main.py
```

In another terminal:

```powershell
curl.exe http://127.0.0.1:8080/healthz
curl.exe http://127.0.0.1:8080/api/products
curl.exe -X POST http://127.0.0.1:8080/api/orders `
  -H "Content-Type: application/json" `
  -d "{\"product_id\":\"coffee\",\"quantity\":2}"
```

## Linux host administration

On an Ubuntu/Debian lab VM, copy/clone this project and run
`sudo bash scripts/provision-linux.sh`. The script creates a locked-down
`ecomsvc` system account and `ecom-app` group, installs the service code under
`/opt/kijani-store`, configures a systemd unit, and enables the service. Check
it with:

```bash
id ecomsvc
stat -c '%A %U:%G %n' /opt/kijani-store /opt/kijani-store/main.py
systemctl --no-pager status kijani-store
sudo bash scripts/network-check.sh 127.0.0.1 8080
```

The provisioning script changes the Linux host and must only be run with
administrator approval on a disposable/authorized lab VM.

## Docker and Kubernetes

The published image is available at [mwebazeivan/kijani-store on Docker Hub](https://hub.docker.com/r/mwebazeivan/kijani-store):

```bash
docker pull mwebazeivan/kijani-store:1.0.0
docker run --rm -d --name kijani-store -p 8080:8080 mwebazeivan/kijani-store:1.0.0
```

To build the image from source instead:

```bash
docker build -t kijani-store:1.0.0 .
docker run --rm -d --name kijani-store -p 8080:8080 kijani-store:1.0.0
docker ps
docker inspect --format '{{.State.Health.Status}}' kijani-store
docker logs kijani-store
```

Create a local three-node test cluster with kind, then deploy the public image:

```bash
kind create cluster --name kijani-store --config kind-config.yaml --image kindest/node:v1.32.0
kubectl config use-context kind-kijani-store
kubectl cluster-info
kubectl apply -f k8s/
kubectl rollout status deployment/kijani-store
kubectl get deployments,pods,services -l app=kijani-store
kubectl scale deployment/kijani-store --replicas=3
kubectl rollout status deployment/kijani-store
kubectl get deployments,pods,services -l app=kijani-store
kubectl port-forward service/kijani-store 8081:80
```

Delete the test cluster when finished with `kind delete cluster --name kijani-store`.

The Deployment sets a non-root identity, read-only root filesystem, dropped
Linux capabilities, resource requests/limits, and HTTP probes. The ConfigMap
keeps non-secret runtime settings outside the image. No credentials or payment
secrets belong in this repository.

## Evidence captures

The `evidence/` directory contains genuine browser captures of the host health
endpoint and the deployed Kubernetes health and product endpoints, plus
numbered terminal captures of Linux service administration, networking, Git,
Docker, Kubernetes rollout/scaling, and API test results. During validation,
the Kubernetes Deployment was scaled from its two-replica manifest default to
three Ready replicas.
