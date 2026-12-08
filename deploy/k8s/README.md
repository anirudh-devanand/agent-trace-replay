# Local Kubernetes manifests

These Deployments cover the API, normalizer, and worker. They are for a **local cluster** (kind/minikube), not a production control plane.

Each app container has CPU/memory requests and limits. The API uses HTTP `/health` and `/ready` probes. The normalizer and worker probe their Prometheus metrics TCP ports.

Postgres and Kafka are not in this folder. Point `atr-config` at services you already run (Compose, kind, or another namespace) before applying.

```sh
docker build -t agent-trace-replay-api:local -f docker/api/Dockerfile .
docker build -t agent-trace-replay-normalizer:local -f docker/normalizer/Dockerfile .
docker build -t agent-trace-replay-worker:local -f docker/worker/Dockerfile .

# kind example
kind load docker-image agent-trace-replay-api:local
kind load docker-image agent-trace-replay-normalizer:local
kind load docker-image agent-trace-replay-worker:local

kubectl apply -k deploy/k8s
```

Do not treat this as a production rollout, managed Kafka, or Kubernetes-native job scheduler.
